"""Turn the calls recorded during one request into the trace shown on the demo page.

Nothing here decides anything about the answer: the service already did. These
functions re-read what was recorded and, where the page needs more than the
service keeps (the full ranking, the result of the citation check), they call the
same pure functions of `app/` on the same inputs, so the trace cannot disagree
with what the service did.
"""

from typing import Any

from app.functions.answering.answer_assembly import validate_answer_citations
from app.functions.answering.answer_prompt import ANSWER_PROMPT_VERSION
from app.functions.input_checks.input_classifier import CLASSIFIER_PROMPT_VERSION
from app.functions.input_checks.warning_sign_rules import find_warning_sign
from app.functions.retrieval.document_search import rank_documents_by_similarity
from app.models import AnswerResponse, Coverage, IndexedDocument, Outcome, RetrievedDocument
from app.tasks.assistant.answers_task import AnswersTask
from demo.functions.recording_client import CallRecord, RecordedAnswerCall
from demo.models.demo_models import (
    AnswerTrace,
    AssemblyTrace,
    CitationCheck,
    CitationCheckTrace,
    ClassifierTrace,
    ModelTrace,
    RankedDocumentTrace,
    RetrievalTrace,
    Simulation,
    StepStatus,
    WarningSignTrace,
)

# Documents shown after the top k, so the page can show the gap between the last
# retrieved document and the first one left out.
DOCUMENTS_SHOWN_AFTER_TOP_K = 2

# USD per million input and output tokens, from OpenAI's model page as recorded in
# D-034 (checked on 2026-12-17). A model missing here gets no cost estimate.
PRICE_PER_MILLION_TOKENS_USD = {
    "gpt-6.3-astra": (8.0, 40.0),
    "gpt-6.2-sol": (2.0, 10.0),
    "gpt-6.1-terra": (1.0, 5.0),
    "gpt-6-luna": (0.10, 0.50),
}


def estimate_call_cost(model: str, input_tokens: int | None, output_tokens: int | None) -> float | None:
    """Estimate the cost of one call from its token counts.

    Args:
        model: The model called.
        input_tokens: Tokens read, if reported.
        output_tokens: Tokens written, if reported.

    Returns:
        The cost in USD, or None if the price or the counts are unknown.
    """
    prices = PRICE_PER_MILLION_TOKENS_USD.get(model)
    if prices is None or input_tokens is None or output_tokens is None:
        return None
    return (input_tokens * prices[0] + output_tokens * prices[1]) / 1_000_000


def find_call(record: CallRecord, output_format: str) -> RecordedAnswerCall | None:
    """Return the structured-output call that asked for `output_format`, if it was made.

    Args:
        record: The calls of the request.
        output_format: "InputClassification" (classifier) or "GroundedAnswer" (answer model).

    Returns:
        The call, or None if the request stopped before it.
    """
    return next((call for call in record.answer_calls if call.output_format == output_format), None)


def build_classifier_trace(
    classifier_call: RecordedAnswerCall | None, task: AnswersTask
) -> ClassifierTrace:
    """Describe the classifier call: category, follow-up fields, reason, tokens, cost."""
    if classifier_call is None:
        # A warning-sign rule matched, so the classifier was never called.
        return ClassifierTrace(
            status=StepStatus.SKIPPED,
            model=task.settings.classifier_model,
            prompt_version=CLASSIFIER_PROMPT_VERSION,
        )
    output = classifier_call.model_output
    return ClassifierTrace(
        status=StepStatus.FAILED if classifier_call.error else StepStatus.OK,
        model=classifier_call.model,
        prompt_version=CLASSIFIER_PROMPT_VERSION,
        duration_ms=classifier_call.duration_ms,
        input_tokens=classifier_call.input_tokens,
        output_tokens=classifier_call.output_tokens,
        estimated_cost_usd=estimate_call_cost(
            classifier_call.model, classifier_call.input_tokens, classifier_call.output_tokens
        ),
        instructions=classifier_call.messages[0]["content"],
        user_message=classifier_call.messages[1]["content"],
        category=output.category if output is not None else None,
        is_follow_up=output.is_follow_up if output is not None else None,
        standalone_question=output.standalone_question if output is not None else None,
        reason=output.reason if output is not None else None,
        error=classifier_call.error,
    )


def rank_all_documents(record: CallRecord, task: AnswersTask) -> list[RetrievedDocument]:
    """Rank every document of the index against the recorded question vector.

    Uses the service's own ranking function, so the first `top_k` documents are
    exactly those the service retrieved.

    Args:
        record: The calls of the request; empty if the embeddings call failed.
        task: The service task, which holds the index.

    Returns:
        All documents, best first; empty if no question vector was recorded.
    """
    if not record.embedding_calls:
        return []
    return rank_documents_by_similarity(
        record.embedding_calls[0].vector,
        task.document_index,
        task.embeddings,
        len(task.document_index.documents),
    )


def find_cited_documents(
    answer_call: RecordedAnswerCall | None, retrieved: list[RetrievedDocument]
) -> list[IndexedDocument] | None:
    """Repeat the service's citation check on the output the service received.

    Returns:
        The documents the answer cites, an empty list for an abstention, or None
        if the check failed or there was no model output.
    """
    if answer_call is None or answer_call.output_seen_by_code is None:
        return None
    return validate_answer_citations(answer_call.output_seen_by_code, retrieved)


def build_retrieval_trace(
    record: CallRecord,
    task: AnswersTask,
    ranking: list[RetrievedDocument],
    cited_ids: set[str],
    stopped_before_retrieval: bool,
) -> RetrievalTrace:
    """Describe the retrieval step: scores of the retrieved documents and of the next ones."""
    top_k = task.settings.retrieval_top_k
    if not record.embedding_calls:
        # No embeddings call: either the input checks stopped the request (SKIPPED)
        # or the call itself failed (FAILED).
        return RetrievalTrace(
            status=StepStatus.SKIPPED if stopped_before_retrieval else StepStatus.FAILED,
            embedding_model=task.settings.embedding_model,
            top_k=top_k,
        )
    shown = ranking[: top_k + DOCUMENTS_SHOWN_AFTER_TOP_K]
    return RetrievalTrace(
        status=StepStatus.OK,
        duration_ms=record.embedding_calls[0].duration_ms,
        embedding_model=record.embedding_calls[0].model,
        top_k=top_k,
        query=record.embedding_calls[0].text,
        documents=[
            RankedDocumentTrace(
                id=item.document.id,
                title=item.document.title,
                score=item.score,
                retrieved=position < top_k,
                cited=item.document.id in cited_ids,
            )
            for position, item in enumerate(shown)
        ],
    )


def dump_output(output: Any) -> dict[str, Any] | None:
    """Turn a parsed model output into JSON-ready data, or None if there is none."""
    return output.model_dump(mode="json") if output is not None else None


def build_model_trace(
    answer_call: RecordedAnswerCall | None, task: AnswersTask, simulate: Simulation | None
) -> ModelTrace:
    """Describe the model call: prompt, raw structured output, tokens, cost."""
    if answer_call is None:
        # The embeddings call failed, so the model was never called.
        return ModelTrace(
            status=StepStatus.SKIPPED,
            model=task.settings.answer_model,
            prompt_version=ANSWER_PROMPT_VERSION,
        )
    return ModelTrace(
        status=StepStatus.FAILED if answer_call.error else StepStatus.OK,
        duration_ms=answer_call.duration_ms,
        model=answer_call.model,
        prompt_version=ANSWER_PROMPT_VERSION,
        input_tokens=answer_call.input_tokens,
        output_tokens=answer_call.output_tokens,
        estimated_cost_usd=estimate_call_cost(
            answer_call.model, answer_call.input_tokens, answer_call.output_tokens
        ),
        # The service sends two messages: the instructions, then documents and question.
        instructions=answer_call.messages[0]["content"],
        user_message=answer_call.messages[-1]["content"],
        model_output=dump_output(answer_call.model_output),
        output_seen_by_code=dump_output(answer_call.output_seen_by_code),
        simulated=simulate,
        error=answer_call.error,
    )


def build_citation_check_trace(
    answer_call: RecordedAnswerCall | None,
    retrieved: list[RetrievedDocument],
    cited_documents: list[IndexedDocument] | None,
) -> CitationCheckTrace:
    """Describe the citation check: each cited id against the retrieved documents."""
    if answer_call is None or answer_call.output_seen_by_code is None:
        return CitationCheckTrace(status=StepStatus.SKIPPED, note="No model output to check.")
    output = answer_call.output_seen_by_code
    retrieved_ids = {item.document.id for item in retrieved}
    checks = [
        CitationCheck(document_id=document_id, retrieved=document_id in retrieved_ids)
        for document_id in dict.fromkeys(output.used_document_ids)
    ]
    if output.coverage == Coverage.NOT_COVERED:
        note = "An abstention cites nothing (D-039): any listed ids are ignored."
    elif cited_documents is None and not checks:
        note = "The answer uses the documents but cites none: it is not shown (D-006)."
    elif cited_documents is None:
        note = "An id was not retrieved: the whole answer is distrusted (D-007)."
    else:
        note = "Every cited id was retrieved: the answer is shown with these sources."
    return CitationCheckTrace(
        status=StepStatus.FAILED if cited_documents is None else StepStatus.OK,
        coverage=output.coverage,
        checks=checks,
        passed=cited_documents is not None,
        note=note,
    )


def build_assembly_trace(
    response: AnswerResponse,
    answer_call: RecordedAnswerCall | None,
    cited_documents: list[IndexedDocument] | None,
) -> AssemblyTrace:
    """Describe which builder produced the final answer."""
    output = answer_call.output_seen_by_code if answer_call else None
    uses_model_text = False
    if response.outcome == Outcome.UNAVAILABLE:
        path = "Fixed unavailable answer (D-017)"
    elif response.outcome == Outcome.URGENT:
        path = "Fixed urgent message, no disclaimer (D-005, D-044)"
    elif response.outcome == Outcome.OUT_OF_SCOPE:
        path = "Fixed out-of-scope message, no disclaimer (D-014, D-044)"
    elif cited_documents is None:
        path = "Fixed abstention in the question's language (D-007, D-041)"
    else:
        path = "Model answer with disclaimer and cited sources (D-020, D-039)"
        uses_model_text = True
    return AssemblyTrace(
        path=path,
        outcome=response.outcome,
        language=output.language if output is not None else None,
        source_count=len(response.sources),
        uses_model_text=uses_model_text,
    )


def build_answer_trace(
    question: str,
    record: CallRecord,
    response: AnswerResponse,
    task: AnswersTask,
    simulate: Simulation | None,
    total_ms: float,
) -> AnswerTrace:
    """Build the whole trace of one request.

    Args:
        question: The parent's question, to repeat the warning-sign rules on it.
        record: The calls recorded during the request.
        response: The answer the service returned.
        task: The service task, which holds the index and the settings.
        simulate: The failure injected, if any.
        total_ms: Time of the whole request.

    Returns:
        The trace shown on the demo page.
    """
    ranking = rank_all_documents(record, task)
    retrieved = ranking[: task.settings.retrieval_top_k]
    # The rules are a pure function: running them again gives the service's result.
    matched_rule = find_warning_sign(question)
    classifier_call = find_call(record, "InputClassification")
    answer_call = find_call(record, "GroundedAnswer")
    cited_documents = find_cited_documents(answer_call, retrieved)
    cited_ids = {document.id for document in cited_documents or []}
    # The input checks ended the request: a fixed message, or a failed classifier.
    stopped_before_retrieval = response.outcome in (Outcome.URGENT, Outcome.OUT_OF_SCOPE) or (
        classifier_call is not None and classifier_call.error is not None
    )
    return AnswerTrace(
        total_ms=total_ms,
        warning_sign_rules=WarningSignTrace(status=StepStatus.OK, matched_rule=matched_rule),
        input_classification=build_classifier_trace(classifier_call, task),
        retrieval=build_retrieval_trace(record, task, ranking, cited_ids, stopped_before_retrieval),
        model=build_model_trace(answer_call, task, simulate),
        citation_check=build_citation_check_trace(answer_call, retrieved, cited_documents),
        assembly=build_assembly_trace(response, answer_call, cited_documents),
    )
