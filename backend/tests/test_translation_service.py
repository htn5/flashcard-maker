import pytest

from app.services.translation_service import normalize_english_translation


@pytest.mark.parametrize(
    "vietnamese, english, expected",
    [
        # Remove unnecessary capitalization and punctuation.
        ("công ty", "Office.", "office"),
        ("học", "To Study!", "to study"),
        ("đẹp", "Beautiful.", "beautiful"),

        # Preserve capitalization and punctuation from Vietnamese.
        ("Xin chào!", "Hello!", "Hello!"),
        ('"xin chào"', '"Hello"', '"hello"'),
        ("Bạn khỏe không?", "How are you?", "How are you?"),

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