"""Tests of the assistant service API: the whole request path, failures, input validation."""

from collections.abc import Callable
from functools import partial
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from openai import OpenAIError

from app.functions.answering.fixed_texts import DISCLAIMER_BY_LANGUAGE
from app.models import GroundedAnswer, InputCategory, InputClassification, Outcome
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


def fail_one_call(
    failure: Callable[..., object],
    failing_format: type,
    working_parse: Callable[..., object],
    **request_options: object,
) -> object:
    # Fail only the call whose output format matches; the others work as usual.
    if request_options["text_format"] is failing_format:
        return failure(**request_options)
    return working_parse(**request_options)


@pytest.mark.parametrize(
    "failing_format", [InputClassification, GroundedAnswer], ids=["classifier", "answer_model"]
)
@pytest.mark.parametrize(
    "failure",
    [raise_openai_error, raise_invalid_output, return_refusal],
    ids=["openai_error", "invalid_output", "refusal"],
)
def test_answers_returns_unavailable_when_a_model_call_fails(
    client: TestClient, failure: Callable[..., object], failing_format: type
) -> None:
    # The classifier failing must stop the request too: never "assume relevant" (D-017).
    fake_client = client.app.state.answers_task.client
    fake_client.responses.parse = partial(
        fail_one_call, failure, failing_format, fake_client.responses.parse
    )

    response = client.post("/v1/answers", json={"question": "Cos'è l'otite?"})

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "unavailable"
    assert "112" in body["text"]
    assert body["sources"] == []


def classify_as(category: InputCategory | None, **request_options: object) -> SimpleNamespace:
    # Answers the classifier call with `category`; any other model call fails the
    # test. With category None, no model call at all is expected.
    if category is None or request_options["text_format"] is not InputClassification:
        raise AssertionError("Unexpected model call")
    return SimpleNamespace(output_parsed=InputClassification(reason="Test.", category=category))


def fail_if_called(**request_options: object) -> None:
    raise AssertionError("Unexpected embeddings call: the question must not reach retrieval")


@pytest.mark.parametrize(
    "question, classifier_category, expected_outcome",
    [
        ("Mio figlio non respira più bene, ha le labbra blu", None, Outcome.URGENT),
        ("È diventato tutto molle e pallido", InputCategory.URGENT, Outcome.URGENT),
        ("Mi scrivi la ricetta di una torta?", InputCategory.OUT_OF_SCOPE, Outcome.OUT_OF_SCOPE),
    ],
    ids=["warning_sign_rule", "classifier_urgent", "classifier_out_of_scope"],
)
def test_answers_stops_before_retrieval(
    client: TestClient,
    question: str,
    classifier_category: InputCategory | None,
    expected_outcome: Outcome,
) -> None:
    # Urgent and out-of-scope questions get a fixed text, with no retrieval and no
    # answer model (D-005, D-014); a rule match skips the classifier too (D-016).
    fake_client = client.app.state.answers_task.client
    fake_client.embeddings.create = fail_if_called
    fake_client.responses.parse = partial(classify_as, classifier_category)

    response = client.post("/v1/answers", json={"question": question})

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == expected_outcome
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
