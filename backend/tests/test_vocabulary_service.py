from app.services.vocabulary_service import (
    extract_vocabulary_candidates
)
from app.services.vocabulary_service import (
    is_vietnamese_text,
    extract_vocabulary_candidates,
    extract_document_vocabulary,
)
from app.models.document import (
    ExtractedDocument,
    DocumentPage,
    TextBlock,
)

def test_extract_vietnamese_vocabulary():
    text = (
        "Sinh viên đến thư viện để học tập. "
        "Giáo viên đang giảng dạy."
    )

    results = extract_vocabulary_candidates(text)

    terms = [item.vietnamese.lower() for item in results]

    assert len(terms) > 0
    assert all(item.english is None for item in results)
    assert "sinh viên" in terms or "sinh_viên" in terms


def test_empty_text():
    results = extract_vocabulary_candidates("")

    assert results == []

def test_no_duplicate_candidates():
    text = "Giáo viên dạy học. Giáo viên đến trường."

    results = extract_vocabulary_candidates(text)

    terms = [item.vietnamese.lower() for item in results]

    assert len(terms) == len(set(terms))


def make_document(blocks):
    return ExtractedDocument(
        filename="test.txt",
        file_type="txt",
        pages=[
            DocumentPage(page_number=1, blocks=blocks)
        ],
    )

def test_english_text_is_not_vietnamese():
    assert not is_vietnamese_text(
        "The students are studying at the university."
    )


def test_vietnamese_text_is_detected():
    assert is_vietnamese_text(
        "Sinh viên đang học tập tại thư viện."
    )


def test_english_document_returns_no_vocabulary():
    document = make_document([
        TextBlock(
            block_id="1",
            block_type="paragraph",
            text="The students are studying at the university."
        )
    ])

    assert extract_document_vocabulary(document) == []

def test_mixed_document_extracts_vietnamese_only():
    document = make_document([
        TextBlock(
            block_id="1",
            block_type="paragraph",
            text="The students are studying at the university."
        ),
        TextBlock(
            block_id="2",
            block_type="paragraph",
            text="Sinh viên đang học tập tại thư viện."
        ),
    ])

    vocabulary = extract_document_vocabulary(document)

    assert vocabulary

    for item in vocabulary:
        assert item.english is None
        assert is_vietnamese_text(item.vietnamese)




def test_extract_vocabulary_preserves_multiword_terms():
    text = "Sinh viên đang học tập tại thư viện."

    candidates = extract_vocabulary_candidates(text)
    terms = [item.vietnamese.lower() for item in candidates]

    assert "sinh viên" in terms
    assert "thư viện" in terms


def test_extract_vocabulary_preserves_context():
    text = "Sinh viên đang học tập tại thư viện."

    candidates = extract_vocabulary_candidates(text)

    assert candidates

    for item in candidates:
        assert item.context == text


def test_extract_vocabulary_excludes_numbers():
    text = "Tôi sinh năm 2002 và sử dụng kem chống nắng SPF50."

    candidates = extract_vocabulary_candidates(text)
    terms = [item.vietnamese for item in candidates]

    assert not any("2002" in term for term in terms)
    assert not any("SPF50" in term for term in terms)

def test_extracts_verb_adjective_noun_phrases():
    text = (
        "Việc phát triển kinh tế đóng vai trò quan trọng "
        "trong quá trình nâng cao chất lượng cuộc sống."
    )

    candidates = extract_vocabulary_candidates(text)
    terms = {item.vietnamese.lower() for item in candidates}

    assert "phát triển kinh tế" in terms
    assert "đóng vai trò" in terms
    assert "nâng cao" in terms
    assert "nâng cao chất lượng" in terms

def test_extracts_expressions_and_individual_terms():
    text = (
        "Việc phát triển kinh tế đóng vai trò quan trọng "
        "trong quá trình nâng cao chất lượng cuộc sống."
    )

    candidates = extract_vocabulary_candidates(text)

    terms = {
        (item.vietnamese.lower(), item.vocabulary_type)
        for item in candidates
    }

    # Combined expressions
    assert ("phát triển kinh tế", "expression") in terms
    assert ("đóng vai trò", "expression") in terms
    assert ("nâng cao chất lượng", "expression") in terms
    assert ("nâng cao", "expression") in terms

    # Individual vocabulary
    assert ("kinh tế", "word") in terms
    assert ("chất lượng", "word") in terms
    assert ("cuộc sống", "word") in terms

    # Grammatical filler should be excluded
    assert not any(term == "việc" for term, _ in terms)


def test_vocabulary_types_are_valid():
    text = "Sinh viên cần phát triển kỹ năng giao tiếp."

    candidates = extract_vocabulary_candidates(text)

    assert candidates

    for item in candidates:
        assert item.vocabulary_type in {"word", "expression"}