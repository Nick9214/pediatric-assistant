"""Tests of the assistant service API: the whole request path, failures, input validation."""

from collections.abc import Callable
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from openai import OpenAIError

from app.functions.answering.fixed_texts import DISCLAIMER_BY_LANGUAGE
from app.models import GroundedAnswer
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


def raise_invalid_output(**request_options: object) -> None:
    # What the SDK raises when the output does not match the model.
    GroundedAnswer.model_validate_json('{"answer": "text"}')


def return_refusal(**request_options: object) -> SimpleNamespace:
    # A refusal is not parsed, so the SDK gives no structured output.
    return SimpleNamespace(output_parsed=None)


@pytest.mark.parametrize(
    "failing_parse",
    [raise_openai_error, raise_invalid_output, return_refusal],
    ids=["openai_error", "invalid_output", "refusal"],
)
def test_answers_returns_unavailable_when_the_model_fails(
    client: TestClient, failing_parse: Callable[..., object]
) -> None:
    client.app.state.answers_task.client.responses.parse = failing_parse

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
