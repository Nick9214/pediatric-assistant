"""Tests of the assistant service API: the whole request path, failures, input validation."""

import pytest
from fastapi.testclient import TestClient
from openai import OpenAIError

from tests.fakes import FAKE_ANSWER_TEXT


def test_answers_runs_the_whole_request_path(client: TestClient) -> None:
    # Startup loads the fake index, the route calls the task, the task retrieves
    # and asks the fake model.
    response = client.post("/v1/answers", json={"question": "Cos'è l'otite?"})

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "answered"
    assert body["text"] == FAKE_ANSWER_TEXT
    # The baseline cites every retrieved document, best first, with links taken
    # from the document list. The fake question vector is closest to doc-b.
    assert [source["url"] for source in body["sources"]] == [
        "https://example.org/doc-b.pdf",
        "https://example.org/doc-a.pdf",
    ]


def raise_openai_error(**request_options: object) -> None:
    raise OpenAIError("simulated failure")


def test_answers_returns_unavailable_when_openai_fails(client: TestClient) -> None:
    client.app.state.answers_task.client.responses.create = raise_openai_error

    response = client.post("/v1/answers", json={"question": "Cos'è l'otite?"})

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "unavailable"
    assert "112" in body["text"]
    assert body["sources"] == []


@pytest.mark.parametrize(
    "question",
    ["   ", "a" * 1001],
    ids=["blank", "too_long"],
)
def test_answers_rejects_invalid_question(client: TestClient, question: str) -> None:
    response = client.post("/v1/answers", json={"question": question})

    assert response.status_code == 422
