import asyncio
import logging
import re

from underthesea import pos_tag

from app.models.vocabulary import VocabularyItem
from app.services.translation.local_translation_service import LocalTranslationService

logger = logging.getLogger(__name__)

# The local model is not safe to run concurrently. This must be shared across
# requests (not created per call) to actually serialize them.
_translation_lock = asyncio.Lock()

POS_LABELS = {
    "N": "Noun",
    "V": "Verb",
    "A": "Adjective",
    "R": "Adverb",
    "P": "Pronoun",
    "E": "Preposition",
    "C": "Conjunction",
    "M": "Numeral",
    "L": "Determiner",
    "I": "Interjection",
}

def detect_part_of_speech(text: str) -> str | None:
    try:
        tagged_words = pos_tag(text)

        if not tagged_words:
            return None

        tags = [tag for _, tag in tagged_words]

        # Determine the main grammatical category.
        first_tag = tags[0]
        base_tag = first_tag[0] if first_tag else None

        label = POS_LABELS.get(base_tag)

        if not label:
            return None

        return label

    except Exception:
        logger.exception("POS detection failed for %r", text)
        return None

def normalize_english_translation(
    vietnamese: str,
    english: str,
) -> str:
    vietnamese = vietnamese.strip()
    english = english.strip()

    if not english:
        return english

    # Preserve capitalization if the Vietnamese source starts
    # with an uppercase letter.
    preserve_capitalization = (
        bool(vietnamese)
        and vietnamese[0].isupper()
    )

    if not preserve_capitalization:
        english = english.lower()

    # Preserve punctuation at the beginning/end only when
    # the Vietnamese source has corresponding punctuation.
    vietnamese_starts_punctuation = (
        bool(vietnamese)
        and vietnamese[0] in '"“‘¿¡([{'
    )

    vietnamese_ends_punctuation = (
        bool(vietnamese)
        and vietnamese[-1] in '.,!?;:…”’")]}'
    )

    if not vietnamese_starts_punctuation:
        english = re.sub(r'^[^\w]+', '', english)

    if not vietnamese_ends_punctuation:
        english = re.sub(r'[^\w]+$', '', english)

    return english.strip()

async def translate_vocabulary(
    vocabulary: list[VocabularyItem],
    translator: LocalTranslationService,
) -> list[VocabularyItem]:
    async def translate_item(item: VocabularyItem):

        # Detect part of speech independently of translation.
        if not item.part_of_speech:
            item.part_of_speech = detect_part_of_speech(
                item.vietnamese
            )

        # Preserve translations already supplied by the document.
        if item.english and item.english.strip():
            item.translation_status = "needs_review"
        else:
            try:
                async with _translation_lock:
                    item.english = await asyncio.to_thread(
                        translator.translate,
                        item.vietnamese,
                    )

                item.translation_status = "needs_review"

            except Exception:
                logger.exception(
                    "Translation failed for %r", item.vietnamese
                )
                item.translation_status = "pending"

        if item.english:
            item.english = normalize_english_translation(
                item.vietnamese,
                item.english,
            )

        return item

    return await asyncio.gather(
        *[translate_item(item) for item in vocabulary]
    )