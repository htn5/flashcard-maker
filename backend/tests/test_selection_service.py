from app.models.selection import TextSelection
from app.services.selection_service import (
    detect_language,
    process_selections,
    clean_selection_text
)


def make_selection(
    selection_id: str,
    text: str,
    bbox: list[float] | None = None,
    page_number: int = 1,
) -> TextSelection:
    return TextSelection(
        selection_id=selection_id,
        text=text,
        page_number=page_number,
        bbox=bbox,
    )


def test_detect_vietnamese():
    assert detect_language("phát triển kinh tế") == "vi"


def test_detect_english():
    assert detect_language("Economic development") == "en"


def test_detect_unknown():
    assert detect_language("12345") == "unknown"


def test_pair_vietnamese_with_english():
    selections = [
        make_selection(
            "1",
            "phát triển kinh tế",
            [0.10, 0.20, 0.35, 0.24],
        ),
        make_selection(
            "2",
            "Economic development",
            [0.10, 0.25, 0.36, 0.29],
        ),
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="bulk",
    )

    assert len(vocabulary) == 1
    assert vocabulary[0].vietnamese == "phát triển kinh tế"
    assert vocabulary[0].english == "Economic development"
    assert unclassified == []


def test_vietnamese_without_translation():
    selections = [
        make_selection(
            "1",
            "cuộc sống",
            [0.10, 0.20, 0.22, 0.24],
        )
    ]

    vocabulary, unclassified = process_selections(selections)

    assert len(vocabulary) == 1
    assert vocabulary[0].vietnamese == "cuộc sống"
    assert vocabulary[0].english is None
    assert unclassified == []


def test_does_not_pair_selections_on_different_pages():
    selections = [
        make_selection(
            "1",
            "cuộc sống",
            [0.10, 0.20, 0.22, 0.24],
            page_number=1,
        ),
        make_selection(
            "2",
            "Life",
            [0.10, 0.21, 0.22, 0.25],
            page_number=2,
        ),
    ]

    vocabulary, unclassified = process_selections(selections)

    assert vocabulary[0].english is None
    assert unclassified == []


def test_english_selection_too_far_away_is_not_paired():
    selections = [
        make_selection(
            "1",
            "cuộc sống",
            [0.10, 0.20, 0.22, 0.24],
        ),
        make_selection(
            "2",
            "Life",
            [0.70, 0.70, 0.85, 0.75],
        ),
    ]

    vocabulary, unclassified = process_selections(selections)

    assert vocabulary[0].english is None
    assert unclassified == []


def test_removes_trailing_punctuation():
    assert clean_selection_text("kinh tế.") == "kinh tế"


def test_removes_surrounding_punctuation():
    assert clean_selection_text("(cuộc sống)") == "cuộc sống"


def test_preserves_internal_punctuation():
    assert clean_selection_text("well-being") == "well-being"


def test_normalizes_whitespace():
    assert clean_selection_text("  phát   triển kinh tế  ") == (
        "phát triển kinh tế"
    )


def test_preserves_internal_comma():
    assert clean_selection_text("anh, chị và em") == (
        "anh, chị và em"
    )

# individual selection tests
def test_individual_mode_keeps_multiline_selection_together():
    selections = [
        make_selection(
            "1",
            "phát triển\nkinh tế",
        )
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="individual",
    )

    assert len(vocabulary) == 1
    assert vocabulary[0].vietnamese == "phát triển kinh tế"
    assert vocabulary[0].english is None
    assert unclassified == []


def test_individual_mode_extracts_vietnamese_parenthetical():
    selections = [
        make_selection(
            "1",
            (
                "broad\n"
                "spectrum protection” "
                "(chống được nhiều loại tác nhân hoặc bước sóng độc hại)"
            ),
        )
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="individual",
    )

    assert len(vocabulary) == 1
    assert vocabulary[0].vietnamese == (
        "chống được nhiều loại tác nhân hoặc bước sóng độc hại"
    )
    assert vocabulary[0].english == "broad spectrum protection"
    assert unclassified == []


def test_individual_mode_keeps_vietnamese_expression_together():
    selections = [
        make_selection("1", "phát triển kinh tế")
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="individual",
    )

    assert len(vocabulary) == 1
    assert vocabulary[0].vietnamese == "phát triển kinh tế"
    assert vocabulary[0].vocabulary_type == "expression"
    assert vocabulary[0].english is None
    assert unclassified == []

# bulk selection tests
def test_bulk_mode_splits_newlines_into_entries():
    selections = [
        make_selection(
            "1",
            "học\nlàm bài\ncông ty",
        )
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="bulk",
    )

    assert len(vocabulary) == 3
    assert [item.vietnamese for item in vocabulary] == [
        "học",
        "làm bài",
        "công ty",
    ]
    assert unclassified == []


def test_bulk_mode_parses_vietnamese_english_pair():
    selections = [
        make_selection("1", "kem - cream")
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="bulk",
    )

    assert len(vocabulary) == 1
    assert vocabulary[0].vietnamese == "kem"
    assert vocabulary[0].english == "cream"
    assert unclassified == []


def test_bulk_mode_splits_vietnamese_entries_with_angle_separator():
    selections = [
        make_selection("1", "nóng >< lạnh")
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="bulk",
    )

    assert len(vocabulary) == 2
    assert [item.vietnamese for item in vocabulary] == [
        "nóng",
        "lạnh",
    ]
    assert all(item.english is None for item in vocabulary)
    assert unclassified == []


def test_bulk_mode_supports_multiple_lines_and_explicit_pairs():
    selections = [
        make_selection(
            "1",
            "nóng >< lạnh\nkem - cream\nhọc\nlàm bài\ncông ty",
        )
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="bulk",
    )

    assert len(vocabulary) == 6

    assert [
        (item.vietnamese, item.english)
        for item in vocabulary
    ] == [
        ("nóng", None),
        ("lạnh", None),
        ("kem", "cream"),
        ("học", None),
        ("làm bài", None),
        ("công ty", None),
    ]

    assert unclassified == []

def test_bulk_separate_highlights_keep_explicit_pairs_separate():
    selections = [
        make_selection("1", "nóng >< lạnh"),
        make_selection("2", "kem - cream"),
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="bulk",
    )

    assert [
        (item.vietnamese, item.english)
        for item in vocabulary
    ] == [
        ("nóng", None),
        ("lạnh", None),
        ("kem", "cream"),
    ]

    assert unclassified == []

def test_individual_highlights_do_not_match_each_other():
    selections = [
        make_selection("1", "kem - cream"),
        make_selection("2", "nóng >< lạnh"),
    ]

    vocabulary, unclassified = process_selections(
        selections,
        selection_mode="individual",
    )

    assert [
        (item.vietnamese, item.english)
        for item in vocabulary
    ] == [
        ("kem", "cream"),
        ("nóng", None),
        ("lạnh", None),
    ]

    assert unclassified == []