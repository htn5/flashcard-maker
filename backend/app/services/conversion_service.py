"""
Convert uploaded documents into a PDF with a text layer, so the frontend can
use a single PDF viewer for every supported format.

- PDF   -> returned unchanged
- DOCX  -> LibreOffice (headless)
- image -> Tesseract OCR, written as a searchable PDF

Uploads are untrusted: the declared extension must match the file's magic
bytes, the original filename is never used on disk, and every external
process runs in a throwaway directory with a timeout.
"""

import asyncio
import io
import logging
import os
import shutil
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops, ImageOps

# Refuse decompression bombs: a tiny file that expands to a huge image.
Image.MAX_IMAGE_PIXELS = 50_000_000

logger = logging.getLogger(__name__)

# Small images are enlarged to about this width before OCR (see _ocr_variants).
OCR_TARGET_WIDTH = 2000
MAX_UPSCALE = 3.0

PDF_EXTENSIONS = {".pdf"}
DOCX_EXTENSIONS = {".docx"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
SUPPORTED_EXTENSIONS = PDF_EXTENSIONS | DOCX_EXTENSIONS | IMAGE_EXTENSIONS

# Leading bytes each declared format must have.
_MAGIC_BYTES = {
    ".pdf": (b"%PDF-",),
    ".docx": (b"PK\x03\x04",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}

_MACOS_SOFFICE = "/Applications/LibreOffice.app/Contents/MacOS/soffice"

# Conversions are CPU heavy; don't run more than a couple at once.
_conversion_slots = asyncio.Semaphore(
    int(os.getenv("CONVERSION_CONCURRENCY", "2"))
)


class ConversionError(Exception):
    """The file could not be converted."""


class UnsupportedFormatError(ConversionError):
    """The extension is not supported, or does not match the file contents."""


class ConversionTimeoutError(ConversionError):
    pass


class ToolNotInstalledError(ConversionError):
    """A required external program (LibreOffice, Tesseract) is missing."""


def get_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def validate_upload(filename: str, data: bytes) -> str:
    """Return the validated extension, or raise UnsupportedFormatError."""
    extension = get_extension(filename)

    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise UnsupportedFormatError(
            f"Unsupported file type '{extension}'. Allowed: {allowed}"
        )

    if not data.startswith(_MAGIC_BYTES[extension]):
        raise UnsupportedFormatError(
            f"File contents do not look like a {extension} file."
        )

    return extension


def _find_tool(env_var: str, candidates: list[str]) -> str:
    configured = os.getenv(env_var)

    for candidate in ([configured] if configured else []) + candidates:
        found = shutil.which(candidate)

        if found:
            return found

    raise ToolNotInstalledError(
        f"Required program not found ({candidates[0]}). "
        f"Install it or set {env_var}."
    )


async def _run(
    command: list[str],
    timeout: float,
    env: dict[str, str] | None = None,
) -> None:
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
    except FileNotFoundError as exc:
        raise ToolNotInstalledError(str(exc)) from exc

    try:
        _, stderr = await asyncio.wait_for(
            process.communicate(), timeout=timeout
        )
    except asyncio.TimeoutError as exc:
        process.kill()
        await process.wait()
        raise ConversionTimeoutError(
            f"Conversion timed out after {timeout:.0f} seconds."
        ) from exc

    if process.returncode != 0:
        detail = stderr.decode(errors="replace").strip()[:500]
        logger.error("%s failed: %s", command[0], detail)
        raise ConversionError("The file could not be converted.")


async def _docx_to_pdf(data: bytes, timeout: float) -> bytes:
    soffice = _find_tool("SOFFICE_PATH", ["soffice", "libreoffice", _MACOS_SOFFICE])

    with tempfile.TemporaryDirectory(prefix="docx-") as tmp:
        workdir = Path(tmp)
        source = workdir / "input.docx"
        source.write_bytes(data)

        await _run(
            [
                soffice,
                # Own profile per run: avoids lock clashes between conversions.
                f"-env:UserInstallation={(workdir / 'profile').as_uri()}",
                "--headless",
                "--convert-to", "pdf",
                "--outdir", str(workdir),
                str(source),
            ],
            timeout,
        )

        output = workdir / "input.pdf"

        if not output.exists():
            raise ConversionError("The file could not be converted.")

        return output.read_bytes()


def _load_image(data: bytes) -> Image.Image:
    """Decode an upload into an upright RGB image."""
    try:
        with Image.open(io.BytesIO(data)) as source:
            # Phone photos store rotation in EXIF rather than in the pixels.
            image = ImageOps.exif_transpose(source)

            if image.mode in ("RGBA", "LA", "P"):
                rgba = image.convert("RGBA")
                backdrop = Image.new("RGBA", rgba.size, "white")
                image = Image.alpha_composite(backdrop, rgba)

            return image.convert("RGB")

    except (
        Image.UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
    ) as exc:
        raise ConversionError("The image could not be read.") from exc


def _ocr_variants(image: Image.Image) -> list[tuple[str, Image.Image]]:
    """
    Versions of the image to try OCR on.

    Tesseract misses small text, which is common in screenshots, so small
    images are enlarged. "darkest" keeps the darkest colour channel per
    pixel, turning coloured text (blue, red, green...) near-black; "gray"
    is the plain conversion, better for coloured backgrounds.
    """
    scale = min(MAX_UPSCALE, max(1.0, OCR_TARGET_WIDTH / image.width))

    if scale > 1:
        image = image.resize(
            (round(image.width * scale), round(image.height * scale)),
            Image.LANCZOS,
        )

    red, green, blue = image.split()
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)

    return [("gray", image.convert("L")), ("darkest", darkest)]


def _confidence_score(tsv: str) -> int:
    """How many words Tesseract is confident about; higher is better."""
    score = 0

    for line in tsv.splitlines()[1:]:
        columns = line.split("\t")

        # level 5 rows are words; the last column is their text.
        if len(columns) < 12 or columns[0] != "5":
            continue

        try:
            confidence = float(columns[10])
        except ValueError:
            continue

        if confidence >= 60 and len(columns[11].strip()) >= 2:
            score += 1

    return score


def _restore_original_image(
    ocr_pdf: bytes, original: Image.Image, extension: str
) -> bytes:
    """
    Swap the (enlarged, grayscale) image Tesseract embedded for the original,
    so the reader shows the real colours. The text layer is untouched.
    """
    try:
        buffer = io.BytesIO()

        if extension in {".jpg", ".jpeg"}:
            original.save(buffer, format="JPEG", quality=90)
        else:
            original.save(buffer, format="PNG")

        with pymupdf.open(stream=ocr_pdf, filetype="pdf") as document:
            page = document[0]
            images = page.get_images(full=True)

            if len(images) != 1:
                return ocr_pdf

            page.replace_image(images[0][0], stream=buffer.getvalue())

            return document.tobytes(garbage=3, deflate=True)

    except Exception:
        logger.exception("Could not restore the original image colours")
        return ocr_pdf


async def _image_to_pdf(extension: str, data: bytes, timeout: float) -> bytes:
    tesseract = _find_tool("TESSERACT_PATH", ["tesseract"])
    languages = os.getenv("OCR_LANGUAGES", "vie+eng")

    original = await asyncio.to_thread(_load_image, data)
    variants = await asyncio.to_thread(_ocr_variants, original)

    best_score = -1
    best_pdf: bytes | None = None

    with tempfile.TemporaryDirectory(prefix="ocr-") as tmp:
        workdir = Path(tmp)

        for name, variant in variants:
            source = workdir / f"{name}.png"
            await asyncio.to_thread(variant.save, source)

            await _run(
                [
                    tesseract,
                    str(source),
                    str(workdir / name),
                    "-l", languages,
                    # Two outputs from one run: the PDF and word confidences.
                    "pdf", "tsv",
                ],
                timeout,
                # One OpenMP thread per process; concurrency is limited above.
                env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            )

            pdf_path = workdir / f"{name}.pdf"
            tsv_path = workdir / f"{name}.tsv"

            if not pdf_path.exists() or not tsv_path.exists():
                raise ConversionError("The file could not be converted.")

            score = _confidence_score(tsv_path.read_text(errors="replace"))

            # On a tie the first variant (plain grayscale) wins.
            if score > best_score:
                best_score = score
                best_pdf = pdf_path.read_bytes()

    assert best_pdf is not None

    return await asyncio.to_thread(
        _restore_original_image, best_pdf, original, extension
    )


async def convert_to_pdf(filename: str, data: bytes) -> bytes:
    """Return the document as PDF bytes with a selectable text layer."""
    extension = validate_upload(filename, data)

    if extension in PDF_EXTENSIONS:
        return data

    timeout = float(os.getenv("CONVERSION_TIMEOUT_SECONDS", "60"))

    async with _conversion_slots:
        if extension in DOCX_EXTENSIONS:
            return await _docx_to_pdf(data, timeout)

        return await _image_to_pdf(extension, data, timeout)
