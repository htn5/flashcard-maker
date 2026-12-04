from pydantic import BaseModel
from typing import Optional, Literal


class VocabularyItem(BaseModel):
    vietnamese: str
    english: Optional[str] = None
    part_of_speech: Optional[str] = None
    source: str = "document"
    context: Optional[str] = None
    context_english: Optional[str] = None
    confidence: float = 1.0
    vocabulary_type: Literal["word", "expression"] = "word"
    translation_status: Literal[
        "pending",
        "needs_review",
        "approved"
    ] = "pending"
