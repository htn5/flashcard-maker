
import re
import unicodedata

from langdetect import detect_langs, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException

from app.models.selection import TextSelection
from app.models.vocabulary import VocabularyItem

from app.services.vietnamese import has_vietnamese_letters

DetectorFactory.seed = 0

# Maximum normalized distance (page-relative) for pairing an English
# selection with a Vietnamese one in bulk mode.
MAX_PAIRING_DISTANCE = 0.20

# "a - b", "a = b" and "a : b" mark an explicit Vietnamese-English pair.
PAIR_PATTERN = re.compile(r"^(.+?)\s+[-=:]\s+(.+)$")


def clean_selection_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()

    while text and unicodedata.category(text[0]).startswith("P"):
        text = text[1:].lstrip()

    while text and unicodedata.category(text[-1]).startswith("P"):
        text = text[:-1].rstrip()

    return text


def detect_language(text: str) -> str:
    normalized = clean_selection_text(text).lower()

    if not normalized:
        return "unknown"

    if has_vietnamese_letters(normalized):
        return "vi"

    if not re.search(r"[a-zA-Z]", normalized):
        return "unknown"

    try:
        predictions = detect_langs(normalized)

        if predictions:
            best = predictions[0]

            if best.lang == "vi" and best.prob >= 0.80:
                return "vi"

            if best.lang == "en" and best.prob >= 0.50:
                return "en"

    except LangDetectException:
        pass

    if re.fullmatch(r"[a-zA-Z\s'-]+", normalized):
        return "en"

    return "unknown"


def selection_distance(
    first: TextSelection,
    second: TextSelection,
) -> float | None:
    if first.bbox is None or second.bbox is None:
        return None

    x1 = (first.bbox[0] + first.bbox[2]) / 2
    y1 = (first.bbox[1] + first.bbox[3]) / 2

    x2 = (second.bbox[0] + second.bbox[2]) / 2
    y2 = (second.bbox[1] + second.bbox[3]) / 2

    return ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5


def vocabulary_type(text: str) -> str:
    return "expression" if len(text.split()) > 1 else "word"


def make_vocabulary_item(
    vietnamese: str,
    english: str | None = None,
) -> VocabularyItem:
    return VocabularyItem(
        vietnamese=vietnamese,
        english=english,
        source="document_selection",
        vocabulary_type=vocabulary_type(vietnamese),
        translation_status=(
            "needs_review" if english else "pending"
        ),
    )

def parse_explicit_entries(
    text: str,
) -> list[tuple[str, str | None]] | None:
    """
    Parse the explicit markers shared by both selection modes.

    Returns entries for "a >< b" (separate Vietnamese entries) and
    "vi - en" (a Vietnamese-English pair, in either order), or None if
    neither applies.
    """
    if "><" in text:
        parts = (clean_selection_text(part) for part in text.split("><"))
        return [(part, None) for part in parts if part]

    match = PAIR_PATTERN.match(text)

    if match:
        vietnamese = clean_selection_text(match.group(1))
        english = clean_selection_text(match.group(2))

        if vietnamese and english:
            # "bread - bánh": the English came first, so flip the pair.
            if (
                detect_language(vietnamese) == "en"
                and detect_language(english) == "vi"
            ):
                vietnamese, english = english, vietnamese

            return [(vietnamese, english)]

    return None


def parse_individual_selection(
    text: str,
) -> list[tuple[str, str | None]]:
    text = text.strip()

    explicit = parse_explicit_entries(text)

    if explicit is not None:
        return explicit

    # Extract Vietnamese parenthetical translations
    vietnamese_phrases = []

    def extract_vietnamese_parenthetical(match):
        phrase = clean_selection_text(match.group(1))

        if detect_language(phrase) == "vi":
            vietnamese_phrases.append(phrase)
            return ""

        return match.group(0)

    remaining_text = re.sub(
        r"\(([^()]*)\)",
        extract_vietnamese_parenthetical,
        text,
    )

    if vietnamese_phrases:
        vietnamese = "; ".join(vietnamese_phrases)
        english = clean_selection_text(remaining_text)

        return [(vietnamese, english or None)]

    cleaned_text = clean_selection_text(text)

    if not cleaned_text:
        return []

    return [(cleaned_text, None)]

def parse_bulk_line(
    text: str,
) -> list[tuple[str, str | None]]:
    """
    Parse one line in Bulk mode.

    Examples:
      nóng >< lạnh  -> two Vietnamese entries
      kem - cream   -> Vietnamese-English pair
      công ty       -> one Vietnamese expression
    """
    text = clean_selection_text(text)

    if not text:
        return []

    explicit = parse_explicit_entries(text)

    if explicit is not None:
        return explicit

    return [(text, None)]

def vocabulary_key(text: str) -> str:
    """
    Identity of a term for duplicate detection.

    Ignores case, surrounding punctuation, repeated whitespace, and Unicode
    composition: PDFs often store "ế" as e + two combining marks, which
    looks identical to the single-character form but compares as different.
    """
    return unicodedata.normalize("NFC", clean_selection_text(text)).casefold()


def deduplicate_vocabulary(
    vocabulary: list[VocabularyItem],
) -> list[VocabularyItem]:
    """
    Keep one item per Vietnamese term, in order of first appearance.

    If the first occurrence has no English translation but a later one
    does, the translation is carried over rather than lost.
    """
    unique: dict[str, VocabularyItem] = {}

    for item in vocabulary:
        key = vocabulary_key(item.vietnamese)

        if not key:
            continue

        kept = unique.get(key)

        if kept is None:
            unique[key] = item
        elif not kept.english and item.english:
            kept.english = item.english
            kept.translation_status = item.translation_status

    return list(unique.values())


def exclude_known_terms(
    vocabulary: list[VocabularyItem],
    known_terms: list[str],
) -> tuple[list[VocabularyItem], int]:
    """
    Drop items the client already has a card for, before they are translated.

    An item that arrives with an English translation (an explicit pair, or
    matched to a nearby English selection) is kept even if the term is
    known: it costs nothing to translate, and the client can use it to fill
    in a card that has no English yet.

    Returns the remaining items and how many were dropped.
    """
    known = {vocabulary_key(term) for term in known_terms}
    known.discard("")

    remaining = [
        item
        for item in vocabulary
        if item.english or vocabulary_key(item.vietnamese) not in known
    ]

    return remaining, len(vocabulary) - len(remaining)


def process_selections(
    selections: list[TextSelection],
    selection_mode: str = "individual",
) -> tuple[list[VocabularyItem], list[TextSelection]]:
    """Turn selections into unique vocabulary items plus unclassified ones."""
    vocabulary, unclassified = _build_vocabulary(selections, selection_mode)

    return deduplicate_vocabulary(vocabulary), unclassified


def _build_vocabulary(
    selections: list[TextSelection],
    selection_mode: str,
) -> tuple[list[VocabularyItem], list[TextSelection]]:
    vocabulary = []
    unclassified = []

    # Individual mode: never automatically pair separate highlights.
    if selection_mode == "individual":
        for selection in selections:
            text = selection.text.strip()
            if not text:
                continue

            if selection.english and selection.english.strip():
                vocabulary.append(
                    make_vocabulary_item(
                        clean_selection_text(text),
                        clean_selection_text(selection.english),
                    )
                )
                continue

            parsed_entries = parse_individual_selection(text)

            for viet_text, english_text in parsed_entries:
                viet_text = clean_selection_text(viet_text)

                if not viet_text:
                    continue

                if english_text is not None:
                    vocabulary.append(
                        make_vocabulary_item(
                            viet_text,
                            clean_selection_text(english_text),
                        )
                    )
                    continue

                language = detect_language(viet_text)

                if language == "vi":
                    vocabulary.append(make_vocabulary_item(viet_text))
                elif language == "unknown":
                    unclassified.append(
                        selection.model_copy(update={"text": viet_text})
                    )

        return vocabulary, unclassified

    # Bulk mode: preserve document order while supporting proximity matching.
    entries = []
    vietnamese = []
    english = []

    for selection in selections:
        text = selection.text.strip()
        if not text:
            continue

        if selection.english and selection.english.strip():
            entries.append({
                "kind": "vocabulary",
                "item": make_vocabulary_item(
                    clean_selection_text(text),
                    clean_selection_text(selection.english),
                ),
            })
            continue

        raw_entries = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        parsed_entries = []

        for line in raw_entries:
            parsed_entries.extend(parse_bulk_line(line))

        for viet_text, english_text in parsed_entries:
            viet_text = clean_selection_text(viet_text)

            if not viet_text:
                continue

            if english_text is not None:
                entries.append({
                    "kind": "vocabulary",
                    "item": make_vocabulary_item(
                        viet_text,
                        clean_selection_text(english_text),
                    ),
                })
                continue

            language = detect_language(viet_text)

            if language == "vi":
                entry = {
                    "kind": "vietnamese",
                    "text": viet_text,
                    "selection": selection.model_copy(
                        update={"text": viet_text}
                    ),
                }
                entries.append(entry)
                vietnamese.append(entry)

            elif language == "en":
                entry = {
                    "kind": "english",
                    "text": viet_text,
                    "selection": selection.model_copy(
                        update={"text": viet_text}
                    ),
                }
                entries.append(entry)
                english.append(entry)

            else:
                entries.append({
                    "kind": "unclassified",
                    "selection": selection.model_copy(
                        update={"text": viet_text}
                    ),
                })

    used_english_ids = set()
    translations = {}

    for viet in vietnamese:
        best_match = None
        best_distance = float("inf")

        for eng in english:
            eng_id = eng["selection"].selection_id

            if eng_id in used_english_ids:
                continue

            if eng["selection"].document_id != viet["selection"].document_id:
                continue

            if eng["selection"].page_number != viet["selection"].page_number:
                continue

            distance = selection_distance(
                viet["selection"],
                eng["selection"],
            )

            if distance is None or distance > MAX_PAIRING_DISTANCE:
                continue

            if distance < best_distance:
                best_distance = distance
                best_match = eng

        if best_match:
            translations[id(viet)] = best_match["text"]
            used_english_ids.add(
                best_match["selection"].selection_id
            )

    for entry in entries:
        if entry["kind"] == "vocabulary":
            vocabulary.append(entry["item"])

        elif entry["kind"] == "vietnamese":
            vocabulary.append(
                make_vocabulary_item(
                    entry["text"],
                    translations.get(id(entry)),
                )
            )

        elif entry["kind"] == "unclassified":
            unclassified.append(entry["selection"])

    return vocabulary, unclassified