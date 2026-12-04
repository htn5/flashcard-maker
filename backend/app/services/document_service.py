
import io
from pathlib import Path

import fitz
from docx import Document

from app.models.document import (
    TextBlock,
    DocumentPage,
    ExtractedDocument
)


def extract_pdf(file_bytes: bytes, filename: str):
    pdf = fitz.open(
        stream=file_bytes,
        filetype="pdf"
    )

    pages = []

    for page_number, page in enumerate(pdf, start=1):
        blocks = []

        for index, block in enumerate(
            page.get_text("dict")["blocks"]
        ):
            if "lines" not in block:
                continue

            text = "\n".join(
                "".join(
                    span["text"] for span in line["spans"]
                )
                for line in block["lines"]
            ).strip()

            if text:
                blocks.append(
                    TextBlock(
                        block_id=f"p{page_number}-b{index}",
                        block_type="paragraph",
                        text=text,
                        page_number=page_number,
                        bbox=list(block["bbox"])
                    )
                )

        pages.append(
            DocumentPage(
                page_number=page_number,
                blocks=blocks
            )
        )

    return ExtractedDocument(
        filename=filename,
        file_type="pdf",
        pages=pages
    )


def extract_docx(file_bytes: bytes, filename: str):
    document = Document(io.BytesIO(file_bytes))

    blocks = []

    for index, paragraph in enumerate(document.paragraphs):
        if paragraph.text.strip():
            blocks.append(
                TextBlock(
                    block_id=f"b{index}",
                    block_type="paragraph",
                    text=paragraph.text.strip()
                )
            )

    for table_index, table in enumerate(document.tables):
        for row_index, row in enumerate(table.rows):
            cells = [cell.text.strip() for cell in row.cells]

            blocks.append(
                TextBlock(
                    block_id=f"t{table_index}-r{row_index}",
                    block_type="table_row",
                    cells=cells
                )
            )

    return ExtractedDocument(
        filename=filename,
        file_type="docx",
        pages=[
            DocumentPage(
                page_number=1,
                blocks=blocks
            )
        ]
    )


def extract_document(filename: str, file_bytes: bytes):
    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        return extract_pdf(file_bytes, filename)

    if extension == ".docx":
        return extract_docx(file_bytes, filename)

    raise ValueError(
        f"Unsupported document format: {extension}"
    )
