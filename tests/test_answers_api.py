"""Tests of the assistant service API: the whole request path and input validation."""

import pytest
from fastapi.testclient import TestClient


def test_answers_runs_the_whole_request_path(client: TestClient) -> None:
    # Startup loads the fake index, the route calls the task, the task retrieves.
    response = client.post("/v1/answers", json={"question": "Cos'è l'otite?"})

    assert response.status_code == 200
    body = response.json()
    # Until step 3 the answer is a placeholder: it covers nothing and cites nothing.
    assert body["outcome"] == "not_covered"
    assert body["sources"] == []


@pytest.mark.parametrize(
    "question",
    ["   ", "a" * 1001],
    ids=["blank", "too_long"],
)
def test_answers_rejects_invalid_question(client: TestClient, question: str) -> None:
    response = client.post("/v1/answers", json={"question": question})

    assert response.status_code == 422
