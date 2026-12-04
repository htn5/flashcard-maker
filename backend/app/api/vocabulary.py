
from fastapi import APIRouter, Request
from app.models.selection import SelectionRequest
from app.services.selection_service import process_selections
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
    }