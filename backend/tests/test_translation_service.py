import pytest

from app.services.translation_service import (
    NameInfo,
    capitalize_name,
    lowercase_common_words,
    normalize_english_translation,
    proper_noun_flags,
)


@pytest.mark.parametrize(
    "vietnamese, english, expected",
    [
        # Remove unnecessary capitalization and punctuation.
        ("công ty", "Office.", "office"),
        ("học", "To Study!", "to study"),
        ("đẹp", "Beautiful.", "beautiful"),

        # Punctuation follows the Vietnamese; capitals do not. A capitalized
        # Vietnamese sentence start does not make the English capitalized.
        ("Xin chào!", "Hello!", "hello!"),
        ('"xin chào"', '"Hello"', '"hello"'),
        ("Bạn khỏe không?", "How are you?", "how are you?"),

        # Preserve punctuation within English translations.
        ("không", "Don't.", "don't"),
        ("nổi tiếng", "Well-known.", "well-known"),

        # Preserve already normalized translations.
        ("công ty", "office", "office"),
        ("xin chào", "hello", "hello"),

        # Handle whitespace.
        ("công ty", "  Office.  ", "office"),
        ("học", "  To study  ", "to study"),

        # Handle empty translations.
        ("công ty", "", ""),
        ("công ty", "   ", ""),
    ],
)
def test_normalize_english_translation(
    vietnamese,
    english,
    expected,
):
    assert normalize_english_translation(
        vietnamese,
        english,
    ) == expected


# --- capitalization -------------------------------------------------------
#
# English is lowercased unless it is "I", an acronym, a proper noun the
# translator capitalized mid-sentence, or the Vietnamese is a name. There is
# no word list, so "Tuesday" or "May" on their own are lowercased.

@pytest.mark.parametrize(
    "text, expected",
    [
        # Ordinary words and sentence starts are lowercased.
        ("Office", "office"),
        ("To Study", "to study"),
        ("How are you", "how are you"),

        # Days and months are not recognized without a word list...
        ("Tuesday", "tuesday"),
        ("May", "may"),
        ("Vietnamese", "vietnamese"),
        # ...unless the translator capitalized them mid-sentence.
        ("See you on Friday", "see you on Friday"),

        # Acronyms.
        ("TV", "TV"),
        ("USA", "USA"),

        # A capital in the middle of a sentence marks a proper noun.
        ("Go to Hanoi", "go to Hanoi"),
        ("I met Linh in Paris", "I met Linh in Paris"),

        # Each sentence start is lowercased too; names inside stay.
        ("It is hot. Go to Hanoi", "it is hot. go to Hanoi"),

        # Title Case with no name in it is not a name.
        ("Thank You", "thank you"),
        ("Good Morning Everyone", "good morning everyone"),

        # Already-lowercase text is left alone.
        ("hello", "hello"),
        ("", ""),
    ],
)
def test_lowercase_common_words(text, expected):
    assert lowercase_common_words(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        # "I" is always capitalized in English, so it is generated, not
        # copied: this also fixes a translator that returned lowercase.
        ("I am happy", "I am happy"),
        ("i am happy", "I am happy"),
        ("I'm tired", "I'm tired"),
        ("i'm tired and i'll go", "I'm tired and I'll go"),
        ("I've seen it", "I've seen it"),
        # Only the pronoun: "i" inside other words is untouched.
        ("it is in india", "it is in india"),
    ],
)
def test_the_pronoun_i_is_always_capitalized(text, expected):
    assert lowercase_common_words(text) == expected


def test_a_name_at_the_start_keeps_its_capital_when_the_source_is_a_name():
    names = NameInfo(first=True, any=True, all=True)

    assert lowercase_common_words("Hanoi", names=names) == "Hanoi"
    # ...but not otherwise: "Beautiful" is only capitalized for grammar.
    assert lowercase_common_words("Beautiful") == "beautiful"


def test_a_multi_word_name_keeps_every_capital():
    names = NameInfo(first=False, any=True, all=False)

    assert (
        lowercase_common_words("Ho Chi Minh City", names=names)
        == "Ho Chi Minh City"
    )


@pytest.mark.parametrize(
    "text, expected",
    [
        ("hanoi", "Hanoi"),
        ("Hanoi", "Hanoi"),
        ("nguyen van an", "Nguyen Van An"),
        ("HO CHI MINH CITY", "Ho Chi Minh City"),
        # Connectors stay lowercase inside a name, but never first.
        ("statue of liberty", "Statue of Liberty"),
        ("the hague", "The Hague"),
    ],
)
def test_capitalize_name_generates_the_capitals(text, expected):
    assert capitalize_name(text) == expected


@pytest.mark.parametrize(
    "vietnamese, expected",
    [
        ("Hà Nội", NameInfo(first=True, any=True, all=True)),
        ("Huế", NameInfo(first=True, any=True, all=True)),
        ("Việt Nam", NameInfo(first=True, any=True, all=True)),
        ("Hà Nội.", NameInfo(first=True, any=True, all=True)),
        ("đi Hà Nội", NameInfo(first=False, any=True, all=False)),
        ("tiếng Việt", NameInfo(first=False, any=True, all=False)),
        ("công ty", NameInfo(first=False, any=False, all=False)),
        ("Xin chào", NameInfo(first=False, any=False, all=False)),
        ("Đẹp", NameInfo(first=False, any=False, all=False)),
        ("", NameInfo(first=False, any=False, all=False)),
    ],
)
def test_proper_noun_flags_from_the_vietnamese_tagger(vietnamese, expected):
    assert proper_noun_flags(vietnamese) == expected


@pytest.mark.parametrize(
    "vietnamese, english, expected",
    [
        # The whole term is a name: capitals are generated even if the
        # translator returned lowercase.
        ("Hà Nội", "Hanoi", "Hanoi"),
        ("Hà Nội", "hanoi", "Hanoi"),
        ("Hà Nội", "Hanoi.", "Hanoi"),
        ("Nguyễn Văn An", "nguyen van an", "Nguyen Van An"),

        # A name inside a longer term: the translator's mid-sentence capital
        # is trusted, the sentence-initial one is not.
        ("đi Hà Nội", "Go to Hanoi", "go to Hanoi"),
        ("Thành phố Hồ Chí Minh", "Ho Chi Minh City", "Ho Chi Minh City"),

        # A name plus a single English word: that word must be the name.
        ("tiếng Việt", "Vietnamese", "Vietnamese"),
        ("tiếng Việt", "vietnamese", "Vietnamese"),

        # Capitalized Vietnamese that is not a name does not force capitals.
        ("Đẹp", "Beautiful", "beautiful"),
        ("Xin chào", "Hello", "hello"),

        # The pronoun is always "I".
        ("tôi", "I", "I"),
        ("tôi", "i", "I"),
    ],
)
def test_normalize_capitalization_follows_the_vietnamese(
    vietnamese, english, expected
):
    assert normalize_english_translation(vietnamese, english) == expected
