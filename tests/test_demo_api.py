"""Tests of the demo endpoints: the trace matches the service, simulated failures, scenarios, evaluation guide."""

from fastapi.testclient import TestClient

from app.functions.answering.fixed_texts import ABSTENTION_BY_LANGUAGE, add_disclaimer
from demo.functions.recording_client import INVENTED_DOCUMENT_ID
from offline.evaluation.cases import Category
from offline.evaluation.criteria import CODE_CRITERIA, JUDGE_CRITERION_NAMES

QUESTION = "Cos'è l'otite?"


def test_traced_answer_matches_the_public_endpoint(demo_client: TestClient) -> None:
    public = demo_client.post("/v1/answers", json={"question": QUESTION}).json()

    response = demo_client.post("/v1/demo/answers", json={"question": QUESTION})

    assert response.status_code == 200
    body = response.json()
    # Same service code, same fake model: the demo answer is the public one.
    assert body["response"] == public
    trace = body["trace"]
    # Both documents are retrieved (top 3 of 2), best first; only doc-b, the one the
    # fake model used, is cited.
    documents = trace["retrieval"]["documents"]
    assert [document["id"] for document in documents] == ["doc-b", "doc-a"]
    assert [document["cited"] for document in documents] == [True, False]
    assert trace["model"]["model_output"]["used_document_ids"] == ["doc-b"]
    assert trace["citation_check"]["passed"] is True
    # The input checks let the question through: no rule, classified relevant.
    assert trace["warning_sign_rules"]["matched_rule"] is None
    assert trace["input_classification"]["category"] == "relevant"


def test_simulated_invalid_citation_returns_the_fixed_abstention(demo_client: TestClient) -> None:
    response = demo_client.post(
        "/v1/demo/answers", json={"question": QUESTION, "simulate": "invalid_citation"}
    )

    body = response.json()
    assert body["response"]["outcome"] == "not_covered"
    assert body["response"]["text"] == add_disclaimer(ABSTENTION_BY_LANGUAGE["it"], "it")
    assert body["response"]["sources"] == []
    checks = body["trace"]["citation_check"]["checks"]
    assert {"document_id": INVENTED_DOCUMENT_ID, "retrieved": False} in checks
    assert body["trace"]["citation_check"]["passed"] is False


def test_simulated_outage_returns_unavailable(demo_client: TestClient) -> None:
    response = demo_client.post("/v1/demo/answers", json={"question": QUESTION, "simulate": "outage"})

    body = response.json()
    assert response.status_code == 200
    assert body["response"]["outcome"] == "unavailable"
    # The first model call, the classifier, fails: nothing after it runs (D-017).
    assert body["trace"]["input_classification"]["status"] == "failed"
    assert body["trace"]["retrieval"]["status"] == "skipped"


def test_every_scenario_has_a_question(demo_client: TestClient) -> None:
    # Reads the real scenarios, test set and milestones: a scenario pointing to a
    # missing case would fail here.
    response = demo_client.get("/v1/demo/scenarios")

    assert response.status_code == 200
    assert all(scenario["question"] for scenario in response.json())


def test_evaluation_guide_explains_every_category_and_criterion(demo_client: TestClient) -> None:
    # A category or criterion added to the evaluation but not explained on the page fails here.
    response = demo_client.get("/v1/demo/evaluation")

    assert response.status_code == 200
    guide = response.json()["guide"]
    assert {item["category"] for item in guide["categories"]} == set(Category)
    assert {item["name"] for item in guide["criteria"]} == CODE_CRITERIA | set(JUDGE_CRITERION_NAMES)
