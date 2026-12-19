"""Tests of the assistant service API: the whole request path, failures, input validation."""

import pytest
from fastapi.testclient import TestClient
from openai import OpenAIError

from app.functions.answering.fixed_texts import DISCLAIMER_BY_LANGUAGE
from tests.fakes import FAKE_ANSWER_TEXT


def test_answers_runs_the_whole_request_path(client: TestClient) -> None:
    # Startup loads the fake index, the route calls the task, the task retrieves
    # and asks the fake model.
    response = client.post("/v1/answers", json={"question": "Cos'è l'otite?"})

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "answered"
    # The code appends the disclaimer in the language reported by the model.
    assert body["text"] == f"{FAKE_ANSWER_TEXT}\n\n{DISCLAIMER_BY_LANGUAGE['it']}"
    # Only the document the fake model used (the closest, doc-b) is cited, with the
    # link taken from the index.
    assert [source["url"] for source in body["sources"]] == ["https://example.org/doc-b"]


def raise_openai_error(**request_options: object) -> None:
    raise OpenAIError("simulated failure")


def test_answers_returns_unavailable_when_openai_fails(client: TestClient) -> None:
    client.app.state.answers_task.client.responses.parse = raise_openai_error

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
