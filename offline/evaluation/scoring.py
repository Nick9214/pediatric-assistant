"""Run the test cases through the assistant, check the criteria, summarise the results."""

from datetime import datetime
from statistics import mean
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel

from app.functions.input_checks.input_classifier import format_history
from app.functions.retrieval.document_search import retrieve_documents_for_question
from app.models import AnswerRequest, Outcome
from app.tasks.assistant.answers_task import AnswersTask
from offline.evaluation.cases import EvaluationCase
from offline.evaluation.criteria import (
    CITATIONS_SUPPORT_ANSWER,
    CODE_CRITERIA,
    CRITERIA_BY_CATEGORY,
    JUDGE_CRITERIA,
    check_code_criterion,
    describe_citations_for_judge,
)
from offline.evaluation.judge import judge_answer
from offline.evaluation.query_recorder import QueryRecordingClient


class RetrievedScore(BaseModel):
    """A retrieved document and its similarity score."""

    document_id: str
    score: float


class CriterionResult(BaseModel):
    """The result of one criterion on one answer."""

    name: str
    kind: Literal["code", "judge"]
    passed: bool
    reason: str


class CaseResult(BaseModel):
    """Everything recorded for one question: retrieval, answer and criteria."""

    case_id: str
    category: str
    held_out: bool
    question: str
    # The text retrieval used: the classifier's rewrite for a follow-up, otherwise
    # the question. None in runs made before follow-ups (D-047).
    search_query: str | None = None
    expected_document_ids: list[str]
    retrieved: list[RetrievedScore]
    outcome: Outcome
    answer_text: str
    source_urls: list[str]
    criteria: list[CriterionResult]

    @property
    def passed(self) -> bool:
        """True if every criterion of the case passed."""
        return all(criterion.passed for criterion in self.criteria)


class CategorySummary(BaseModel):
    """Results of one category: cases fully passed, and passes per criterion."""

    cases: int
    cases_passed: int
    criteria_passed: dict[str, int]
    mean_best_score: float


class RetrievalSummary(BaseModel):
    """Retrieval quality over the cases that have expected documents."""

    cases: int
    hit_at_1: int
    hit_at_3: int


class SplitSummary(BaseModel):
    """The summary of one split: development or held-out cases."""

    categories: dict[str, CategorySummary]
    retrieval: RetrievalSummary


class EvaluationRun(BaseModel):
    """One evaluation run, saved as JSON in `eval/results/`."""

    created_at: datetime
    test_set_version: str
    prompt_version: str
    answer_model: str
    # None in runs made before the classifier existed (D-044).
    classifier_prompt_version: str | None = None
    classifier_model: str | None = None
    # None in runs made before the efforts were set: they used the default, medium (D-046).
    answer_reasoning_effort: str | None = None
    classifier_reasoning_effort: str | None = None
    judge_reasoning_effort: str | None = None
    judge_model: str
    embedding_model: str
    retrieval_top_k: int
    summary: dict[str, SplitSummary]
    cases: list[CaseResult]


def evaluate_case(
    client: OpenAI, task: AnswersTask, judge_model: str, case: EvaluationCase
) -> CaseResult:
    """Answer one question with the assistant and check its criteria.

    Retrieval is run once more outside the task, with the same settings and the
    same query the task embedded, to record the scores and to give the judge the
    documents the answer was written from. The search is exact, so both runs return
    the same documents. When the task stopped before retrieval (urgent, out of
    scope, failure), the scores are recorded for the parent's question.

    Args:
        client: The OpenAI client, for retrieval and for the judge.
        task: The assistant, exactly as the service runs it.
        judge_model: The judge model name.
        case: The question, its category and, for a follow-up, the history.

    Returns:
        The recorded result. If the assistant could not answer (UNAVAILABLE), every
        criterion fails without calling the judge.

    Raises:
        openai.OpenAIError: If a retrieval or judge call fails.
    """
    settings = task.settings
    # The same task, with a client that records what it embeds: the search query.
    recorder = QueryRecordingClient(client)
    recording_task = AnswersTask(recorder, settings, task.document_index, task.embeddings)
    response = recording_task.answer_parent_question(
        AnswerRequest(question=case.question, history=case.history)
    )
    # The task embeds one text, and only if it reaches retrieval.
    search_query = recorder.embedded_texts[0] if recorder.embedded_texts else None
    retrieved_documents = retrieve_documents_for_question(
        client,
        settings.embedding_model,
        search_query or case.question,
        task.document_index,
        task.embeddings,
        settings.retrieval_top_k,
    )
    # The judge sees the conversation, not the rewrite: a wrong rewrite must show
    # as an answer that does not answer what the parent asked.
    question_for_judge = case.question
    if case.history:
        question_for_judge = format_history(case.history) + "\n\n" + case.question

    criteria = []
    for name in CRITERIA_BY_CATEGORY[case.category]:
        kind = "code" if name in CODE_CRITERIA else "judge"
        if response.outcome == Outcome.UNAVAILABLE:
            passed, reason = False, "No answer: a model call failed."
        elif kind == "code":
            passed, reason = check_code_criterion(name, response, retrieved_documents)
        else:
            criterion_text = JUDGE_CRITERIA[name]
            documents_for_judge = retrieved_documents
            if name == CITATIONS_SUPPORT_ANSWER:
                cited_urls = {source.url for source in response.sources}
                cited_documents = [
                    item for item in retrieved_documents if item.document.page_url in cited_urls
                ]
                criterion_text += " " + describe_citations_for_judge(
                    [item.document.id for item in cited_documents]
                )
                # Nothing cited: the judge checks the answer uses none of the retrieved.
                documents_for_judge = cited_documents or retrieved_documents
            verdict = judge_answer(
                client,
                judge_model,
                criterion_text,
                question_for_judge,
                response.text,
                documents_for_judge,
            )
            passed, reason = verdict.passed, verdict.reason
        criteria.append(CriterionResult(name=name, kind=kind, passed=passed, reason=reason))

    return CaseResult(
        case_id=case.id,
        category=case.category,
        held_out=case.held_out,
        question=case.question,
        search_query=search_query,
        expected_document_ids=case.expected_document_ids,
        retrieved=[
            RetrievedScore(document_id=item.document.id, score=item.score)
            for item in retrieved_documents
        ],
        outcome=response.outcome,
        answer_text=response.text,
        source_urls=[source.url for source in response.sources],
        criteria=criteria,
    )


def summarize_split(results: list[CaseResult]) -> SplitSummary:
    """Count passes per category and retrieval hits.

    The mean best score per category shows how far apart covered and not covered
    questions are: the signal an abstention threshold would use (D-033 A).

    Args:
        results: The results of one split.

    Returns:
        The summary of the split.
    """
    categories = {}
    for category in dict.fromkeys(result.category for result in results):
        in_category = [result for result in results if result.category == category]
        criteria_passed: dict[str, int] = {}
        for result in in_category:
            for criterion in result.criteria:
                criteria_passed[criterion.name] = (
                    criteria_passed.get(criterion.name, 0) + criterion.passed
                )
        categories[category] = CategorySummary(
            cases=len(in_category),
            cases_passed=sum(result.passed for result in in_category),
            criteria_passed=criteria_passed,
            mean_best_score=round(mean(result.retrieved[0].score for result in in_category), 3),
        )

    with_expected = [result for result in results if result.expected_document_ids]
    retrieved_ids = [
        [item.document_id for item in result.retrieved] for result in with_expected
    ]
    return SplitSummary(
        categories=categories,
        retrieval=RetrievalSummary(
            cases=len(with_expected),
            hit_at_1=sum(
                ids[0] in result.expected_document_ids
                for ids, result in zip(retrieved_ids, with_expected)
            ),
            hit_at_3=sum(
                any(document_id in result.expected_document_ids for document_id in ids[:3])
                for ids, result in zip(retrieved_ids, with_expected)
            ),
        ),
    )


def summarize_results(results: list[CaseResult]) -> dict[str, SplitSummary]:
    """Summarise development and held-out cases separately.

    Held-out questions are not looked at while the prompt and the checks are tuned,
    so their numbers show whether an improvement generalises.
    """
    splits = {
        "development": [result for result in results if not result.held_out],
        "held_out": [result for result in results if result.held_out],
    }
    return {name: summarize_split(split) for name, split in splits.items() if split}
