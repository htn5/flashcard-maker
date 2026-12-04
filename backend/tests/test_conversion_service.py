import asyncio
import io
import shutil

import pymupdf
import pytest
from docx import Document
from PIL import Image

from app.services import conversion_service
from app.services.conversion_service import (
    ConversionError,
    ConversionTimeoutError,
    ToolNotInstalledError,
    UnsupportedFormatError,
    convert_to_pdf,
    validate_upload,
)

HAS_TESSERACT = shutil.which("tesseract") is not None
HAS_SOFFICE = any(
    shutil.which(name)
    for name in (
        "soffice",
        "libreoffice",
        conversion_service._MACOS_SOFFICE,
    )
)


def make_pdf(text: str = "hello") -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    return document.tobytes()


def make_png(
    text: str = "hello world",
    color: tuple[float, float, float] = (0, 0, 0),
    dpi: int = 200,
) -> bytes:
    """Render text onto a PNG so OCR has something to read."""
    document = pymupdf.open()
    page = document.new_page(width=400, height=120)
    page.insert_text((20, 70), text, fontsize=36, color=color)
    return page.get_pixmap(dpi=dpi).tobytes("png")


def make_docx(text: str = "hello world") -> bytes:
    buffer = io.BytesIO()
    document = Document()
    document.add_paragraph(text)
    document.save(buffer)
    return buffer.getvalue()


def pdf_text(pdf_bytes: bytes) -> str:
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        return "".join(page.get_text() for page in document)


def run(coroutine):
    return asyncio.run(coroutine)


# --- validation -----------------------------------------------------------

@pytest.mark.parametrize(
    "filename, data",
    [
        ("notes.txt", b"hello"),
        ("archive.zip", b"PK\x03\x04"),
        ("noextension", b"%PDF-1.7"),
    ],
)
def test_rejects_unsupported_extensions(filename, data):
    with pytest.raises(UnsupportedFormatError):
        validate_upload(filename, data)


@pytest.mark.parametrize(
    "filename, data",
    [
        # Extension says one thing, contents say another.
        ("fake.pdf", b"not a pdf"),
        ("fake.docx", b"%PDF-1.7"),
        ("fake.png", make_pdf()),
        ("fake.jpg", b"\x89PNG\r\n\x1a\n"),
    ],
)
def test_rejects_mismatched_contents(filename, data):
    with pytest.raises(UnsupportedFormatError):
        validate_upload(filename, data)


def test_extension_check_is_case_insensitive():
    assert validate_upload("SCAN.PNG", make_png()) == ".png"
    assert validate_upload("Photo.JPEG", b"\xff\xd8\xff\xe0") == ".jpeg"


# --- pass-through ---------------------------------------------------------

def test_pdf_is_returned_unchanged():
    data = make_pdf()

    assert run(convert_to_pdf("doc.pdf", data)) == data


# --- images ---------------------------------------------------------------

@pytest.mark.skipif(not HAS_TESSERACT, reason="tesseract is not installed")
def test_image_becomes_searchable_pdf():
    result = run(convert_to_pdf("scan.png", make_png("hello world")))

    assert result.startswith(b"%PDF-")
    assert "hello" in pdf_text(result).lower()


# --- docx -----------------------------------------------------------------

@pytest.mark.skipif(not HAS_SOFFICE, reason="LibreOffice is not installed")
def test_docx_becomes_pdf_with_text():
    result = run(convert_to_pdf("doc.docx", make_docx("xin chao")))

    assert result.startswith(b"%PDF-")
    assert "xin chao" in pdf_text(result).lower()


# --- failure handling -----------------------------------------------------

def test_missing_tesseract_is_reported(monkeypatch):
    monkeypatch.setenv("TESSERACT_PATH", "/nonexistent/tesseract")
    monkeypatch.setattr(conversion_service.shutil, "which", lambda _: None)

    with pytest.raises(ToolNotInstalledError):
        run(convert_to_pdf("scan.png", make_png()))


def test_missing_libreoffice_is_reported(monkeypatch):
    monkeypatch.setattr(conversion_service.shutil, "which", lambda _: None)

    with pytest.raises(ToolNotInstalledError):
        run(convert_to_pdf("doc.docx", make_docx()))


def test_failed_process_raises_conversion_error():
    # `false` exits non-zero without producing output.
    with pytest.raises(ConversionError):
        run(conversion_service._run(["false"], timeout=5))


def test_slow_process_times_out():
    with pytest.raises(ConversionTimeoutError):
        run(conversion_service._run(["sleep", "5"], timeout=0.2))


def test_uploaded_filename_is_never_used_on_disk(monkeypatch, tmp_path):
    """A path-like filename must not influence where files are written."""
    seen = {}

    async def fake_run(command, timeout, env=None):
        seen["command"] = command
        raise ConversionError("stop here")

    monkeypatch.setattr(conversion_service, "_run", fake_run)
    monkeypatch.setattr(
        conversion_service, "_find_tool", lambda *_: "/usr/bin/tesseract"
    )

    with pytest.raises(ConversionError):
        run(convert_to_pdf("../../etc/evil.png", make_png()))

    assert not any("evil" in part for part in seen["command"])


# --- image preprocessing --------------------------------------------------

def test_small_images_are_enlarged_for_ocr():
    small = Image.new("RGB", (1000, 400), "white")

    sizes = {name: v.size for name, v in conversion_service._ocr_variants(small)}

    assert sizes["gray"] == (2000, 800)
    assert sizes["darkest"] == (2000, 800)


def test_large_images_are_not_resized_for_ocr():
    large = Image.new("RGB", (3000, 500), "white")

    for _, variant in conversion_service._ocr_variants(large):
        assert variant.size == (3000, 500)


def test_enlarging_is_capped():
    tiny = Image.new("RGB", (100, 50), "white")

    sizes = {name: v.size for name, v in conversion_service._ocr_variants(tiny)}

    assert sizes["gray"] == (300, 150)


def test_darkest_variant_turns_coloured_text_dark():
    blue = Image.new("RGB", (2000, 10), (30, 90, 200))

    variants = dict(conversion_service._ocr_variants(blue))

    # Plain grayscale of this blue is mid-gray; "darkest" is near-black.
    assert variants["darkest"].getpixel((0, 0)) == 30
    assert variants["gray"].getpixel((0, 0)) > 80


def test_confidence_score_counts_only_confident_words():
    header = "\t".join(["level"] * 12)
    rows = [
        "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t95\tchào",    # counted
        "5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t30\tnoise",   # low confidence
        "5\t1\t1\t1\t1\t3\t0\t0\t10\t10\t96\t|",       # too short
        "4\t1\t1\t1\t1\t0\t0\t0\t10\t10\t-1\t",        # not a word row
    ]

    assert conversion_service._confidence_score("\n".join([header, *rows])) == 1


def test_corrupt_image_with_valid_signature_is_a_conversion_error():
    with pytest.raises(ConversionError):
        run(convert_to_pdf("broken.png", b"\x89PNG\r\n\x1a\n" + b"garbage"))


@pytest.mark.skipif(not HAS_TESSERACT, reason="tesseract is not installed")
def test_coloured_text_is_recognised_and_colour_is_kept():
    blue = (0.05, 0.35, 0.75)

    result = run(convert_to_pdf("blue.png", make_png("hello world", color=blue)))

    # The text layer exists...
    assert "hello" in pdf_text(result).lower()

    # ...and the page still shows the original colours, not the grayscale
    # copy that was used for OCR.
    with pymupdf.open(stream=result, filetype="pdf") as document:
        pixmap = document[0].get_pixmap(dpi=72)

    pixels = [
        pixmap.pixel(x, y)
        for x in range(0, pixmap.width, 2)
        for y in range(0, pixmap.height, 2)
    ]
    darkest = min(pixels, key=sum)

    assert darkest[2] > darkest[0] + 40, f"expected a blue pixel, got {darkest}"


@pytest.mark.skipif(not HAS_TESSERACT, reason="tesseract is not installed")
def test_low_resolution_image_is_still_readable():
    # A small image still works end to end. (Clean synthetic text reads fine
    # either way; the benefit of enlarging shows on real screenshots.)
    result = run(convert_to_pdf("small.png", make_png("hello world", dpi=60)))

    assert "hello" in pdf_text(result).lower()
