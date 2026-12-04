
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, StringConstraints

from app.models.selection import SelectionRequest
from app.models.vocabulary import VocabularyItem
from app.services.selection_service import (
    exclude_known_terms,
    process_selections,
)
from app.services.translation_service import translate_vocabulary

router = APIRouter(prefix="/api/vocabulary", tags=["Vocabulary"])

@router.post("/process-selections")
async def process_document_selections(
    payload: SelectionRequest,
    request: Request,
):
    vocabulary, unclassified = process_selections(
        payload.selections,
        selection_mode=payload.selection_mode,
    )

    # Skip terms the client already has, so only new words are translated.
    vocabulary, already_known = exclude_known_terms(
        vocabulary,
        payload.known_terms,
    )

    translator = request.app.state.translator

    vocabulary = await translate_vocabulary(
        vocabulary,
        translator,
    )

    return {
        "vocabulary": [
            item.model_dump()
            for item in vocabulary
        ],
        "unclassified": [
            item.model_dump()
            for item in unclassified
        ],
        "vocabulary_count": len(vocabulary),
        "already_known": already_known,
    }


class TranslateRequest(BaseModel):
    # One term or short phrase typed by the user, not a document.
    vietnamese: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=300),
    ]


@router.post("/translate")
async def translate_term(payload: TranslateRequest, request: Request):
    """
    Translate one Vietnamese term again, e.g. after the user fixed a typo.

    `english` is null when translation failed; the client keeps what the
    user already has in that case.
    """
    [item] = await translate_vocabulary(
        [VocabularyItem(vietnamese=payload.vietnamese)],
        request.app.state.translator,
    )

    return {
        "english": item.english or None,
        "part_of_speech": item.part_of_speech,
        "translation_status": item.translation_status,
    }
