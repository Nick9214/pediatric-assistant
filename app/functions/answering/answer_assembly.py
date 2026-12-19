"""Check the model's citations and build the answer shown to the parent (D-006, D-007, D-039)."""

from app.functions.answering.answer_sources import build_sources_for_documents
from app.functions.answering.fixed_texts import (
    ABSTENTION_BY_LANGUAGE,
    add_disclaimer,
    select_text_for_language,
)
from app.models import (
    AnswerResponse,
    Coverage,
    GroundedAnswer,
    IndexedDocument,
    Outcome,
    RetrievedDocument,
)


def validate_answer_citations(
    grounded_answer: GroundedAnswer, retrieved_documents: list[RetrievedDocument]
) -> list[IndexedDocument] | None:
    """Return the documents the answer may cite, or None if its citations are invalid.

    Rules:
    - an abstention (`not_covered`) cites nothing, whatever ids the model listed:
      it uses no information from the documents (D-039);
    - any other answer must cite at least one document, and every cited id must be
      one of the documents retrieved for this question. An id that was not
      retrieved means the model did not follow the rules, so the whole answer is
      distrusted, not only that citation (D-006, D-007).

    Args:
        grounded_answer: The model's structured answer.
        retrieved_documents: The documents retrieved for the question.

    Returns:
        The cited documents, in the model's order and without repeats; an empty
        list for an abstention; None if the citations fail the check.
    """
    if grounded_answer.coverage == Coverage.NOT_COVERED:
        return []
    retrieved_by_id = {item.document.id: item.document for item in retrieved_documents}
    cited_ids = list(dict.fromkeys(grounded_answer.used_document_ids))
    if not cited_ids or any(document_id not in retrieved_by_id for document_id in cited_ids):
        return None
    return [retrieved_by_id[document_id] for document_id in cited_ids]


def build_grounded_response(
    grounded_answer: GroundedAnswer, cited_documents: list[IndexedDocument]
) -> AnswerResponse:
    """Build the response from an answer whose citations passed the check.

    Args:
        grounded_answer: The model's structured answer.
        cited_documents: The documents returned by `validate_answer_citations`.

    Returns:
        NOT_COVERED with no sources for an abstention, otherwise ANSWERED with the
        cited documents as sources. A partially covered answer is ANSWERED: its
        text says which point the sources do not cover. The disclaimer is appended
        in both cases (D-020).
    """
    outcome = (
        Outcome.NOT_COVERED
        if grounded_answer.coverage == Coverage.NOT_COVERED
        else Outcome.ANSWERED
    )
    return AnswerResponse(
        outcome=outcome,
        text=add_disclaimer(grounded_answer.answer, grounded_answer.language),
        sources=build_sources_for_documents(cited_documents),
    )


def build_abstention_response(language: str) -> AnswerResponse:
    """Build the fixed abstention used when the citations fail the check (D-007).

    The model's text is not shown: it may rely on a document that was not retrieved.

    Args:
        language: The language of the question, as reported by the model.

    Returns:
        A NOT_COVERED answer with the fixed text and the disclaimer, and no sources.
    """
    text = select_text_for_language(ABSTENTION_BY_LANGUAGE, language)
    return AnswerResponse(outcome=Outcome.NOT_COVERED, text=add_disclaimer(text, language))
