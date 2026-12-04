from app.models.vocabulary import VocabularyItem
from app.services.vietnamese import has_vietnamese_letters


def looks_vietnamese(text: str) -> bool:
    return has_vietnamese_letters(text)


def detect_translation_pairs(cells: list[str]) -> list[VocabularyItem]:
    if len(cells) < 2:
        return []

    first = cells[0].strip()
    second = cells[1].strip()

    if not first or not second:
        return []

    if looks_vietnamese(first) and not looks_vietnamese(second):
        vietnamese, english = first, second

    elif looks_vietnamese(second) and not looks_vietnamese(first):
        vietnamese, english = second, first

    else:
        return []

    return [
        VocabularyItem(
            vietnamese=vietnamese,
            english=english,
            source="document",
            confidence=0.9
        )
    ]
