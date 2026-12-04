
from pydantic import BaseModel
from typing import Optional


class TextBlock(BaseModel):
    block_id: str
    block_type: str
    text: str = ""
    cells: Optional[list[str]] = None
    page_number: int = 1
    bbox: Optional[list[float]] = None


class DocumentPage(BaseModel):
    page_number: int
    blocks: list[TextBlock]


class ExtractedDocument(BaseModel):
    filename: str
    file_type: str
    pages: list[DocumentPage]
