import shutil

import pymupdf
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import documents
from app.api.documents import router
from app.services import conversion_service

# A minimal app: importing app.main would pull in the ML model stack.
app = FastAPI()
app.include_router(router)
client = TestClient(app)


def make_pdf() -> bytes:
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "hello")
    return document.tobytes()


def post(filename: str, data: bytes, content_type: str = "application/octet-stream"):
    return client.post(
        "/api/documents/convert",
        files={"file": (filename, data, content_type)},
    )


def test_pdf_passes_through():
    data = make_pdf()
    response = post("doc.pdf", data, "application/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == data


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed")
def test_image_upload_returns_searchable_pdf():
    document = pymupdf.open()
    page = document.new_page(width=400, height=120)
    page.insert_text((20, 70), "hello world", fontsize=36)
    png = page.get_pixmap(dpi=200).tobytes("png")

    response = post("scan.png", png, "image/png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"

    with pymupdf.open(stream=response.content, filetype="pdf") as result:
        assert "hello" in result[0].get_text().lower()


def test_unsupported_type_is_400():
    response = post("notes.txt", b"hello", "text/plain")

    assert response.status_code == 400
    assert "Unsupported" in response.json()["detail"]


def test_mismatched_contents_are_400():
    response = post("fake.pdf", b"definitely not a pdf")

    assert response.status_code == 400


def test_oversized_upload_is_413(monkeypatch):
    monkeypatch.setattr(documents, "MAX_UPLOAD_BYTES", 100)

    response = post("big.pdf", b"%PDF-" + b"0" * 500, "application/pdf")

    assert response.status_code == 413


@pytest.mark.parametrize(
    "error, status",
    [
        (conversion_service.ConversionTimeoutError("slow"), 504),
        (conversion_service.ToolNotInstalledError("missing"), 503),
        (conversion_service.ConversionError("broken"), 422),
    ],
)
def test_conversion_errors_map_to_http_status(monkeypatch, error, status):
    async def fail(filename, data):
        raise error

    monkeypatch.setattr(documents, "convert_to_pdf", fail)

    response = post("doc.pdf", make_pdf(), "application/pdf")

    assert response.status_code == status


def test_missing_tool_message_does_not_leak_paths(monkeypatch):
    async def fail(filename, data):
        raise conversion_service.ToolNotInstalledError("/usr/local/secret/path")

    monkeypatch.setattr(documents, "convert_to_pdf", fail)

    response = post("doc.pdf", make_pdf(), "application/pdf")

    assert "/usr/local" not in response.text
