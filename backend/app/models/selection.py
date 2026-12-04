
from pydantic import BaseModel, Field
from typing import Optional, Literal


class TextSelection(BaseModel):
    selection_id: str
    text: str
    english: Optional[str] = None
    page_number: int = 1
    bbox: Optional[list[float]] = None

class SelectionRequest(BaseModel):
    selections: list[TextSelection] = Field(min_length=1)
    selection_mode: Literal["individual", "bulk"] = "individual"
