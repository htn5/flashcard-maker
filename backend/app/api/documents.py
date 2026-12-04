import os

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response

from app.services.conversion_service import (
    ConversionError,
    ConversionTimeoutError,
    ToolNotInstalledError,
    UnsupportedFormatError,
    convert_to_pdf,
)

router = APIRouter(prefix="/api/documents", tags=["Documents"])

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "20")) * 1024 * 1024
_CHUNK_SIZE = 1024 * 1024


async def _read_limited(upload: UploadFile) -> bytes:
    """Read the upload, refusing anything over the size limit."""
    chunks = []
    total = 0

    while chunk := await upload.read(_CHUNK_SIZE):
        total += len(chunk)

        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )

        chunks.append(chunk)

    return b"".join(chunks)


@router.post("/convert")
async def convert_document(file: UploadFile = File(...)):
    """Convert a PDF, DOCX or image into a PDF with a text layer."""
    data = await _read_limited(file)

    try:
        pdf_bytes = await convert_to_pdf(file.filename or "", data)

    except UnsupportedFormatError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except ConversionTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc

    except ToolNotInstalledError as exc:
        # A server configuration problem, not something the user can fix.
        raise HTTPException(
            status_code=503,
            detail="This file type is not available on the server right now.",
        ) from exc

    except ConversionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return Response(content=pdf_bytes, media_type="application/pdf")
