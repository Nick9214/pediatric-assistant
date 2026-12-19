"""Tests of the citation check and of how the answer is built (D-006, D-007, D-039)."""

import pytest

from app.functions.answering.answer_assembly import (
    build_abstention_response,
    build_grounded_response,
    validate_answer_citations,
)
from app.functions.answering.fixed_texts import ABSTENTION_BY_LANGUAGE, DISCLAIMER_BY_LANGUAGE
from app.models import Coverage, GroundedAnswer, Outcome, RetrievedDocument
from tests.fakes import build_fake_document_index

RETRIEVED = [
    RetrievedDocument(document=document, score=0.5)
    for document in build_fake_document_index(["doc-a", "doc-b", "doc-c"], "fake-model").documents
]


def build_answer(coverage: Coverage, used_document_ids: list[str]) -> GroundedAnswer:
    return GroundedAnswer(
        answer="Testo.", coverage=coverage, used_document_ids=used_document_ids, language="fr"
    )


@pytest.mark.parametrize(
    "used_document_ids",
    [["doc-b", "doc-x"], []],
    ids=["id_not_retrieved", "answer_without_citations"],
)
def test_citation_check_rejects_invalid_citations(used_document_ids: list[str]) -> None:
    answer = build_answer(Coverage.COVERED, used_document_ids)

    assert validate_answer_citations(answer, RETRIEVED) is None
    # The task then shows the fixed abstention, in the question's language.
    response = build_abstention_response(answer.language)
    assert response.outcome == Outcome.NOT_COVERED
    assert response.text.startswith(ABSTENTION_BY_LANGUAGE["fr"])
    assert response.sources == []


def test_answer_cites_only_the_documents_the_model_used() -> None:
    answer = build_answer(Coverage.PARTIALLY_COVERED, ["doc-c", "doc-a", "doc-c"])

    response = build_grounded_response(answer, validate_answer_citations(answer, RETRIEVED))

    assert response.outcome == Outcome.ANSWERED
    # Model's order, no repeats; doc-b was retrieved but not used, so not cited.
    assert [source.url for source in response.sources] == [
        "https://example.org/doc-c",
        "https://example.org/doc-a",
    ]
    assert response.text == f"Testo.\n\n{DISCLAIMER_BY_LANGUAGE['fr']}"


def test_abstention_cites_nothing_even_if_the_model_lists_ids() -> None:
    answer = build_answer(Coverage.NOT_COVERED, ["doc-a"])

    response = build_grounded_response(answer, validate_answer_citations(answer, RETRIEVED))

    assert response.outcome == Outcome.NOT_COVERED
    assert response.sources == []
