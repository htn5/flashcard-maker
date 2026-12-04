
from pydantic import BaseModel, Field
from typing import Optional, Literal


class TextSelection(BaseModel):
    selection_id: str
    # Which uploaded document this came from. Selections from different
    # documents are never paired with each other.
    document_id: Optional[str] = None
    text: str
    english: Optional[str] = None
    page_number: int = 1
    bbox: Optional[list[float]] = None

class SelectionRequest(BaseModel):
    selections: list[TextSelection] = Field(min_length=1)
    selection_mode: Literal["individual", "bulk"] = "individual"
    # Vietnamese terms the client already has cards for. They are not
    # translated again, which is what makes adding to a list cheap.
    known_terms: list[str] = Field(default_factory=list, max_length=5000)
