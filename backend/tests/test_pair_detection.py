
from app.services.pair_detection_service import detect_translation_pairs


def test_detect_translation_pairs():
    cells = ["sinh viên", "student"]

    results = detect_translation_pairs(cells)

    assert len(results) == 1
    assert results[0].vietnamese == "sinh viên"
    assert results[0].english == "student"
    assert results[0].source == "document"


def test_empty_cells():
    results = detect_translation_pairs(["", ""])

    assert results == []


def test_single_cell():
    results = detect_translation_pairs(["sinh viên"])

    assert results == []
