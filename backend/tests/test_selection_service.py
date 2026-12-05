import pytest

import unicodedata

from app.models.selection import TextSelection
from app.models.vocabulary import VocabularyItem
from app.services.selection_service import (
    deduplicate_vocabulary,
    exclude_known_terms,
    detect_language,
    process_selections,
    clean_selection_text
)


def make_selection(
    selection_id: str,
    text: str,
    bbox: list[float] | None = None,
    page_number: int = 1,
    document_id: str | None = None,
) -> TextSelection:
    return TextSelection(
        selection_id=selection_id,
        text=text,
        page_number=page_number,
        bbox=bbox,
        document_id=document_id,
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


@pytest.mark.parametrize("mode", ["individual", "bulk"])
@pytest.mark.parametrize(
    "text, vietnamese, english",
    [
        ("bánh - bread", "bánh", "bread"),
        ("bread - bánh", "bánh", "bread"),
        ("Bread - Bánh mì", "Bánh mì", "Bread"),
        ("good morning = chào buổi sáng", "chào buổi sáng", "good morning"),
        ("kem - cream", "kem", "cream"),
    ],
)
def test_pair_works_with_either_language_first(
    mode, text, vietnamese, english
):
    vocabulary, unclassified = process_selections(
        [make_selection("1", text)],
        selection_mode=mode,
    )

    assert [(item.vietnamese, item.english) for item in vocabulary] == [
        (vietnamese, english)
    ]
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

# --- duplicates -----------------------------------------------------------

def test_same_term_on_different_pages_appears_once():
    selections = [
        make_selection("1", "công ty", page_number=1),
        make_selection("2", "công ty", page_number=3),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="individual")

    assert [item.vietnamese for item in vocabulary] == ["công ty"]


def test_duplicates_ignore_case_whitespace_and_punctuation():
    selections = [
        make_selection("1", "công ty"),
        make_selection("2", "Công  Ty"),
        make_selection("3", "công ty."),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="bulk")

    assert len(vocabulary) == 1
    # The first spelling wins.
    assert vocabulary[0].vietnamese == "công ty"


def test_decomposed_and_composed_unicode_are_the_same_term():
    composed = "kết quả"
    decomposed = unicodedata.normalize("NFD", composed)
    assert composed != decomposed

    selections = [
        make_selection("1", composed),
        make_selection("2", decomposed),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="individual")

    assert len(vocabulary) == 1


def test_duplicate_within_one_bulk_highlight_appears_once():
    selections = [make_selection("1", "nóng >< lạnh >< nóng")]

    vocabulary, _ = process_selections(selections, selection_mode="bulk")

    assert [item.vietnamese for item in vocabulary] == ["nóng", "lạnh"]


def test_first_occurrence_order_is_kept():
    selections = [
        make_selection("1", "mèo"),
        make_selection("2", "nhà"),
        make_selection("3", "mèo"),
        make_selection("4", "cây"),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="individual")

    assert [item.vietnamese for item in vocabulary] == ["mèo", "nhà", "cây"]


def test_translation_from_a_later_duplicate_is_kept():
    items = [
        VocabularyItem(vietnamese="kem"),
        VocabularyItem(
            vietnamese="Kem",
            english="cream",
            translation_status="needs_review",
        ),
    ]

    result = deduplicate_vocabulary(items)

    assert len(result) == 1
    assert result[0].vietnamese == "kem"
    assert result[0].english == "cream"
    assert result[0].translation_status == "needs_review"


def test_existing_translation_is_not_overwritten_by_a_duplicate():
    items = [
        VocabularyItem(vietnamese="kem", english="cream"),
        VocabularyItem(vietnamese="kem", english="ice cream"),
    ]

    result = deduplicate_vocabulary(items)

    assert [item.english for item in result] == ["cream"]


# --- multiple documents ---------------------------------------------------

def test_selections_from_different_documents_are_not_paired():
    # Same page number and almost the same position, but different files.
    selections = [
        make_selection(
            "1", "công ty", [0.10, 0.20, 0.35, 0.24], document_id="doc-a"
        ),
        make_selection(
            "2", "company", [0.30, 0.20, 0.45, 0.24], document_id="doc-b"
        ),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="bulk")

    assert [(v.vietnamese, v.english) for v in vocabulary] == [("công ty", None)]


def test_selections_from_the_same_document_are_still_paired():
    selections = [
        make_selection(
            "1", "công ty", [0.10, 0.20, 0.35, 0.24], document_id="doc-a"
        ),
        make_selection(
            "2", "company", [0.30, 0.20, 0.45, 0.24], document_id="doc-a"
        ),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="bulk")

    assert [(v.vietnamese, v.english) for v in vocabulary] == [
        ("công ty", "company")
    ]


# --- duplicates are resolved by English pairing ---------------------------

def test_duplicate_term_keeps_the_copy_that_has_an_english_pairing():
    # "bánh" is selected twice. Only the second copy sits next to English.
    selections = [
        make_selection("1", "bánh", [0.10, 0.10, 0.20, 0.14], page_number=1),
        make_selection("2", "bánh", [0.10, 0.50, 0.20, 0.54], page_number=3),
        make_selection("3", "cake", [0.25, 0.50, 0.40, 0.54], page_number=3),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="bulk")

    assert [(v.vietnamese, v.english) for v in vocabulary] == [("bánh", "cake")]


def test_unpaired_duplicate_is_dropped_whichever_comes_first():
    # Same as above, but the paired copy is selected first.
    selections = [
        make_selection("1", "bánh", [0.10, 0.50, 0.20, 0.54], page_number=3),
        make_selection("2", "cake", [0.25, 0.50, 0.40, 0.54], page_number=3),
        make_selection("3", "bánh", [0.10, 0.10, 0.20, 0.14], page_number=1),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="bulk")

    assert [(v.vietnamese, v.english) for v in vocabulary] == [("bánh", "cake")]


def test_repeated_english_word_still_pairs_with_each_vietnamese_term():
    # "company" is selected twice, next to two different Vietnamese terms.
    # Neither English selection may be dropped, or one term loses its pairing.
    selections = [
        make_selection("1", "công ty", [0.10, 0.10, 0.30, 0.14], page_number=1),
        make_selection("2", "company", [0.32, 0.10, 0.45, 0.14], page_number=1),
        make_selection("3", "hãng", [0.10, 0.60, 0.20, 0.64], page_number=2),
        make_selection("4", "company", [0.22, 0.60, 0.35, 0.64], page_number=2),
    ]

    vocabulary, _ = process_selections(selections, selection_mode="bulk")

    assert [(v.vietnamese, v.english) for v in vocabulary] == [
        ("công ty", "company"),
        ("hãng", "company"),
    ]


# --- skipping terms the client already has --------------------------------

def test_known_terms_are_dropped_before_translation():
    items = [VocabularyItem(vietnamese="công ty"), VocabularyItem(vietnamese="học")]

    remaining, dropped = exclude_known_terms(items, ["công ty"])

    assert [item.vietnamese for item in remaining] == ["học"]
    assert dropped == 1


def test_known_terms_match_ignoring_case_spacing_and_unicode_form():
    items = [VocabularyItem(vietnamese="Kết  Quả")]
    decomposed = unicodedata.normalize("NFD", "kết quả")

    remaining, dropped = exclude_known_terms(items, [decomposed])

    assert remaining == []
    assert dropped == 1


def test_known_term_with_an_english_translation_is_kept():
    # It costs nothing to translate and may fill in a card with no English.
    items = [VocabularyItem(vietnamese="bánh", english="cake")]

    remaining, dropped = exclude_known_terms(items, ["bánh"])

    assert len(remaining) == 1
    assert dropped == 0


def test_blank_known_terms_are_ignored():
    items = [VocabularyItem(vietnamese="học")]

    remaining, _ = exclude_known_terms(items, ["", "   "])

    assert len(remaining) == 1
