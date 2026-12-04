
import re

from langdetect import DetectorFactory, detect_langs
from langdetect.lang_detect_exception import LangDetectException
from underthesea import chunk

from app.models.vocabulary import VocabularyItem
from app.services.pair_detection_service import detect_translation_pairs
from app.services.vietnamese import has_vietnamese_letters


# Make language detection results reproducible.
DetectorFactory.seed = 0

STOP_WORDS = {
    "và", "của", "là", "có", "được", "cho", "trong",
    "những", "các", "một", "này", "đó", "với", "khi",
    "đã", "sẽ", "thì", "mà", "ở", "theo", "từ", "về",
    "để", "bởi", "như", "cũng", "rất", "hơn", "hay",
    "việc"
}

ALLOWED_POS = {"N", "Np", "Nc", "Nu", "V", "A"}

def is_vietnamese_text(text: str) -> bool:
    """Determine whether a text portion is likely Vietnamese."""
    if not text or len(re.findall(r"[a-zA-Z]", text)) < 3:
        return False

    try:
        predictions = detect_langs(text)

        if predictions:
            best = predictions[0]

            # Accept Vietnamese when the detector is reasonably confident.
            if best.lang == "vi" and best.prob >= 0.75:
                return True

            # Reject clearly identified English or other languages.
            if best.lang != "vi" and best.prob >= 0.85:
                return False

    except LangDetectException:
        pass

    # Fallback for short Vietnamese text that the detector cannot classify.
    return has_vietnamese_letters(text)


def detect_document_language(document) -> str:
    """Classify a document based on its text portions."""
    vietnamese_found = False
    other_language_found = False

    for page in document.pages:
        for block in page.blocks:
            portions = []

            if block.text:
                portions.append(block.text)

            if block.cells:
                portions.extend(block.cells)

            for portion in portions:
                if not portion.strip():
                    continue

                if is_vietnamese_text(portion):
                    vietnamese_found = True
                else:
                    other_language_found = True

    if vietnamese_found and other_language_found:
        return "mixed"

    if vietnamese_found:
        return "vietnamese"

    return "other"


def split_text_into_portions(text: str) -> list[str]:
    """Split text into sentences or separate lines for language detection."""
    return [
        portion.strip()
        for portion in re.split(r"(?<=[.!?。！？])\s+|\n+", text)
        if portion.strip()
    ]

def normalize_term(term: str) -> str:
    """Normalize a segmented Vietnamese term."""
    return " ".join(term.replace("_", " ").split()).strip()


def is_valid_candidate(term: str, pos: str) -> bool:
    """Filter out terms that are unlikely to be useful vocabulary."""
    if pos not in ALLOWED_POS:
        return False

    if len(term) < 2:
        return False

    if term.lower() in STOP_WORDS:
        return False

    # Exclude numbers and mixed alphanumeric terms.
    if re.search(r"\d", term):
        return False

    # Exclude punctuation-only terms.
    if not re.search(r"[a-zA-ZÀ-ỹ]", term):
        return False

    return True

def extract_vocabulary_candidates(text: str) -> list[VocabularyItem]:
    """Extract standalone vocabulary and meaningful multi-chunk expressions."""
    if not text.strip() or not is_vietnamese_text(text):
        return []

    tagged_chunks = chunk(text)

    parsed_chunks = [
        {
            "word": normalize_term(word),
            "pos": pos,
            "tag": chunk_tag
        }
        for word, pos, chunk_tag in tagged_chunks
    ]

    candidates = {}

    def add_candidate(term: str, vocabulary_type: str, pos: str):
        term = normalize_term(term)

        if not is_valid_candidate(term, pos):
            return

        key = (term.lower(), vocabulary_type)

        candidates[key] = {
            "term": term,
            "type": vocabulary_type
        }

    i = 0

    while i < len(parsed_chunks):
        current = parsed_chunks[i]
        word = current["word"]
        pos = current["pos"]

        # Verb + adjective + noun phrase:
        # e.g. nâng cao chất lượng
        if (
            pos == "V"
            and i + 2 < len(parsed_chunks)
            and parsed_chunks[i + 1]["pos"] == "A"
            and parsed_chunks[i + 2]["tag"].endswith("NP")
        ):
            adjective = parsed_chunks[i + 1]["word"]
            noun_phrase = parsed_chunks[i + 2]["word"]

            # Preserve the complete expression.
            add_candidate(
                f"{word} {adjective} {noun_phrase}",
                "expression",
                "N"
            )

            # Preserve the useful verb-adjective expression.
            add_candidate(
                f"{word} {adjective}",
                "expression",
                "V"
            )

            # Preserve the noun phrase as an independent term.
            add_candidate(noun_phrase, "word", parsed_chunks[i + 2]["pos"])

            i += 3
            continue

        # Verb + adjective:
        # e.g. nâng cao
        if (
            pos == "V"
            and i + 1 < len(parsed_chunks)
            and parsed_chunks[i + 1]["pos"] == "A"
        ):
            adjective = parsed_chunks[i + 1]["word"]

            add_candidate(
                f"{word} {adjective}",
                "expression",
                "V"
            )

            i += 2
            continue

        # Verb + noun phrase:
        # e.g. phát triển kinh tế
        if (
            pos == "V"
            and i + 1 < len(parsed_chunks)
            and parsed_chunks[i + 1]["tag"].endswith("NP")
        ):
            noun_phrase = parsed_chunks[i + 1]["word"]

            # Preserve the combined expression.
            add_candidate(
                f"{word} {noun_phrase}",
                "expression",
                "N"
            )

            # Preserve both independently useful components.
            add_candidate(word, "word", pos)
            add_candidate(
                noun_phrase,
                "word",
                parsed_chunks[i + 1]["pos"]
            )

            i += 2
            continue

        # Preserve standalone noun and adjective phrases.
        if current["tag"].endswith(("NP", "AP")):
            add_candidate(word, "word", pos)

        # Preserve standalone verbs.
        elif pos == "V":
            add_candidate(word, "word", pos)

        i += 1

    return [
        VocabularyItem(
            vietnamese=item["term"],
            english=None,
            source="pending_translation",
            context=text.strip(),
            confidence=(
                0.8 if item["type"] == "expression" else 0.7
            ),
            vocabulary_type=item["type"]
        )
        for item in candidates.values()
    ]

def extract_existing_vocabulary(document) -> list[VocabularyItem]:
    """Find existing Vietnamese-English pairs in structured table rows."""
    vocabulary = []

    for page in document.pages:
        for block in page.blocks:
            if block.block_type == "table_row" and block.cells:
                vocabulary.extend(
                    detect_translation_pairs(block.cells)
                )

    # Keep the first translation found for each Vietnamese term.
    unique = {}

    for item in vocabulary:
        key = item.vietnamese.strip().lower()

        if key and key not in unique:
            unique[key] = item

    return list(unique.values())


def extract_document_vocabulary(document) -> list[VocabularyItem]:
    """
    Extract vocabulary from a document.

    Existing translations take priority. Additional candidates are
    extracted only from Vietnamese text portions.
    """
    # First, reuse translations already present in the document.
    existing_pairs = extract_existing_vocabulary(document)

    # Track translated terms so they are not added again as candidates.
    existing_terms = {
        item.vietnamese.strip().lower()
        for item in existing_pairs
    }

    results = list(existing_pairs)

    # English-only documents will not produce Vietnamese candidates.
    document_language = detect_document_language(document)

    if document_language == "other":
        return results

    for page in document.pages:
        for block in page.blocks:
            portions = []

            if block.text:
                portions.extend(split_text_into_portions(block.text))

            # Also inspect table cells for Vietnamese terms that do not
            # already have a matching English translation.
            if block.cells:
                portions.extend(block.cells)

            for portion in portions:
                if not is_vietnamese_text(portion):
                    continue

                candidates = extract_vocabulary_candidates(portion)

                for item in candidates:
                    key = item.vietnamese.strip().lower()

                    if key not in existing_terms:
                        results.append(item)
                        existing_terms.add(key)

    return results
