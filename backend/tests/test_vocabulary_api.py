import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.vocabulary import router


class FakeTranslator:
    def __init__(self, result="Hello.", fail=False):
        self.result = result
        self.fail = fail
        self.seen = []

    def translate(self, text):
        self.seen.append(text)

        if self.fail:
            raise RuntimeError("model unavailable")

        return self.result


def make_client(translator) -> TestClient:
    # A minimal app: importing app.main would load the real model.
    app = FastAPI()
    app.include_router(router)
    app.state.translator = translator

    return TestClient(app)


def test_translates_the_term_it_is_given():
    translator = FakeTranslator("Hello.")
    client = make_client(translator)

    response = client.post(
        "/api/vocabulary/translate", json={"vietnamese": "xin chào"}
    )

    assert response.status_code == 200
    assert translator.seen == ["xin chào"]

    body = response.json()
    # Normalized like every other translation: lowercase, no stray period.
    assert body["english"] == "hello"
    assert body["translation_status"] == "needs_review"


def test_surrounding_whitespace_is_ignored():
    translator = FakeTranslator()
    client = make_client(translator)

    client.post("/api/vocabulary/translate", json={"vietnamese": "  công ty  "})

    assert translator.seen == ["công ty"]


@pytest.mark.parametrize(
    "payload",
    [
        {"vietnamese": ""},
        {"vietnamese": "   "},
        {"vietnamese": "a" * 301},
        {},
    ],
)
def test_invalid_input_is_rejected(payload):
    client = make_client(FakeTranslator())

    response = client.post("/api/vocabulary/translate", json=payload)

    assert response.status_code == 422


def test_failed_translation_returns_no_english_instead_of_an_error():
    client = make_client(FakeTranslator(fail=True))

    response = client.post(
        "/api/vocabulary/translate", json={"vietnamese": "xin chào"}
    )

    assert response.status_code == 200
    assert response.json()["english"] is None
    assert response.json()["translation_status"] == "pending"


def selection(selection_id, text):
    return {"selection_id": selection_id, "text": text, "page_number": 1}


def test_process_selections_only_translates_terms_the_client_lacks():
    translator = FakeTranslator("Student.")
    client = make_client(translator)

    response = client.post(
        "/api/vocabulary/process-selections",
        json={
            "selections": [selection("1", "công ty"), selection("2", "học sinh")],
            "selection_mode": "individual",
            "known_terms": ["Công ty"],
        },
    )

    assert response.status_code == 200
    body = response.json()

    # "công ty" was already in the client's list: not translated, not returned.
    assert translator.seen == ["học sinh"]
    assert [item["vietnamese"] for item in body["vocabulary"]] == ["học sinh"]
    assert body["already_known"] == 1


def test_process_selections_without_known_terms_translates_everything():
    translator = FakeTranslator("Word.")
    client = make_client(translator)

    response = client.post(
        "/api/vocabulary/process-selections",
        json={
            "selections": [selection("1", "công ty"), selection("2", "học sinh")],
            "selection_mode": "individual",
        },
    )

    assert response.status_code == 200
    assert sorted(translator.seen) == ["công ty", "học sinh"]
    assert response.json()["already_known"] == 0
