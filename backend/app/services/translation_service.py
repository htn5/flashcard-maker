import asyncio
import logging
import re
from functools import lru_cache
from typing import NamedTuple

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

@lru_cache(maxsize=1024)
def _pos_tags(text: str) -> tuple[tuple[str, str], ...]:
    """Tag a Vietnamese term. Cached: each term is tagged for part of speech
    and again when checking for names, and re-translation repeats terms."""
    return tuple(pos_tag(text))


def detect_part_of_speech(text: str) -> str | None:
    try:
        tagged_words = _pos_tags(text)

        if not tagged_words:
            return None

        tags = [tag for _, tag in tagged_words]

        # Determine the main grammatical category.
        first_tag = tags[0]
        base_tag = first_tag[0] if first_tag else None

        if base_tag == "M":
            return None

        label = POS_LABELS.get(base_tag)

        if not label:
            return None

        return label

    except Exception:
        logger.exception("POS detection failed for %r", text)
        return None

_ENGLISH_WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")
_SENTENCE_END = ".!?…"

# Words that stay lowercase inside a name: "Statue of Liberty".
_NAME_CONNECTORS = {"of", "the", "and", "in", "on", "at", "for", "to"}


class NameInfo(NamedTuple):
    """What the Vietnamese tagger says about names in a source term."""

    first: bool  # the first word is a name
    any: bool  # some word is a name
    all: bool  # the whole term is a name ("Hà Nội")


def proper_noun_flags(vietnamese: str) -> NameInfo:
    """
    Use the Vietnamese tagger to spot names in the source term.

    Names such as "Hà Nội", "Huế" or "Việt Nam" are tagged Np; ordinary
    words that merely start with a capital ("Xin chào", "Đẹp") are not.
    This is the only place name knowledge comes from: there is no word list.
    """
    vietnamese = vietnamese.strip()
    nothing = NameInfo(False, False, False)

    if not vietnamese:
        return nothing

    try:
        # Ignore punctuation tokens; only real words count.
        tags = [
            tag
            for word, tag in _pos_tags(vietnamese)
            if any(char.isalnum() for char in word)
        ]
    except Exception:
        logger.exception("Name detection failed for %r", vietnamese)
        return nothing

    if not tags:
        return nothing

    return NameInfo(
        first=tags[0] == "Np",
        any="Np" in tags,
        all=all(tag == "Np" for tag in tags),
    )


def capitalize_name(text: str) -> str:
    """
    Write English text as a name: every word capitalized except connectors
    like "of" and "the" (but never the first word). Generated from the
    Vietnamese saying this is a name, not copied from the translator's
    casing, so "hanoi" becomes "Hanoi".
    """
    words = list(_ENGLISH_WORD.finditer(text))
    pieces = []
    cursor = 0

    for index, match in enumerate(words):
        word = match.group()
        is_connector = index > 0 and word.lower() in _NAME_CONNECTORS

        pieces.append(text[cursor : match.start()])
        pieces.append(
            word.lower()
            if is_connector
            else word[0].upper() + word[1:].lower()
        )
        cursor = match.end()

    pieces.append(text[cursor:])

    return "".join(pieces)


def _keeps_capital(
    word: str,
    *,
    at_sentence_start: bool,
    is_first_word: bool,
    next_is_capitalized: bool,
    is_title_case: bool,
    names: NameInfo,
) -> bool:
    if not word[0].isupper():
        return True  # already lowercase: nothing to decide

    # Acronyms: TV, USA.
    if len(word) > 1 and word.isupper():
        return True

    if at_sentence_start:
        # A capital that starts a sentence is just grammar, unless the
        # Vietnamese says this is a name ("Hà Nội"), or it begins a
        # multi-word name ("Ho Chi Minh City") in a term that has one.
        if is_first_word and names.first:
            return True

        return names.any and next_is_capitalized

    # A capital in the middle of a sentence is how the translator marks a
    # proper noun ("go to Hanoi"). The exception is Title Case text like
    # "Thank You", where every word is capitalized and nothing is a name.
    return not (is_title_case and not names.any)


def lowercase_common_words(
    text: str,
    *,
    names: NameInfo = NameInfo(False, False, False),
) -> str:
    """
    Lowercase English text, except: the pronoun "I" (always capitalized in
    English, so it is written that way, not copied), acronyms, and proper
    nouns the translator capitalized mid-sentence or the Vietnamese marks
    as names.
    """
    words = list(_ENGLISH_WORD.finditer(text))

    if not words:
        return text

    capitalized = [match.group()[0].isupper() for match in words]
    is_title_case = len(words) >= 2 and all(capitalized)

    pieces = []
    cursor = 0

    for index, match in enumerate(words):
        word = match.group()
        gap = text[words[index - 1].end() if index else 0 : match.start()]
        at_sentence_start = index == 0 or any(c in _SENTENCE_END for c in gap)

        # "I'm" -> base "I", apostrophe "'", rest "m"
        base, apostrophe, rest = re.fullmatch(
            r"([A-Za-z]+)(['’]?)(.*)", word
        ).groups()

        if base.lower() == "i":
            # I, I'm, I'll, I've, I'd
            result = "I" + apostrophe + rest.lower()
        elif _keeps_capital(
            word,
            at_sentence_start=at_sentence_start,
            is_first_word=index == 0,
            next_is_capitalized=(
                index + 1 < len(words) and capitalized[index + 1]
            ),
            is_title_case=is_title_case,
            names=names,
        ):
            result = word
        else:
            result = word.lower()

        pieces.append(text[cursor : match.start()])
        pieces.append(result)
        cursor = match.end()

    pieces.append(text[cursor:])

    return "".join(pieces)


def normalize_english_translation(
    vietnamese: str,
    english: str,
) -> str:
    vietnamese = vietnamese.strip()
    english = english.strip()

    if not english:
        return english

    names = proper_noun_flags(vietnamese)
    english_words = len(_ENGLISH_WORD.findall(english))

    if names.all or (names.any and english_words == 1):
        # The Vietnamese is a name (or has one, and the English is a single
        # word, so that word must be it): write it as a name.
        english = capitalize_name(english)
    else:
        english = lowercase_common_words(english, names=names)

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