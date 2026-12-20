"""Models of the demo endpoints: the trace of an answer, the scenarios, the evaluation view.

They are a contract between the demo backend and the static page in `frontend/`,
not part of the public answers API.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from app.models import AnswerRequest, AnswerResponse, HistoryMessage, Outcome


class Simulation(StrEnum):
    """A failure the demo can inject into one request, to show how the service reacts.

    - INVALID_CITATION: the model's answer is altered to cite a document that was
      not retrieved; the citation check must replace it with the fixed abstention (D-007).
    - OUTAGE: every model call fails, so the first one, the classifier, fails; the
      service must return the fixed UNAVAILABLE answer (D-017).
    """

    INVALID_CITATION = "invalid_citation"
    OUTAGE = "outage"


class StepStatus(StrEnum):
    """How a step of the workflow went for one request."""

    OK = "ok"
    FAILED = "failed"
    SKIPPED = "skipped"
    NOT_ACTIVE = "not_active"


class DemoAnswerRequest(AnswerRequest):
    """A question asked from the demo page, with an optional injected failure.

    The question and the history are those of the public contract (`AnswerRequest`).

    Attributes:
        simulate: The failure to inject; None for a normal request.
    """

    simulate: Simulation | None = None


class RankedDocumentTrace(BaseModel):
    """One document of the ranking computed for the question.

    Attributes:
        id: The document id.
        title: The document title.
        score: Cosine similarity with the question.
        retrieved: True if the document was among the top k sent to the model.
        cited: True if the final answer cites it.
    """

    id: str
    title: str
    score: float
    retrieved: bool
    cited: bool


class RetrievalTrace(BaseModel):
    """The retrieval step: the question embedding and the ranking of the documents.

    Attributes:
        status: How the step went.
        duration_ms: Time of the embeddings call.
        embedding_model: The embedding model.
        top_k: How many documents are sent to the model.
        query: The text embedded: the question, or the classifier's rewrite of a
            follow-up (D-047). None when the step did not run.
        documents: The top k documents, then the next ones, to show the gap.
    """

    status: StepStatus
    duration_ms: float | None = None
    embedding_model: str
    top_k: int
    query: str | None = None
    documents: list[RankedDocumentTrace] = Field(default_factory=list)


class ModelTrace(BaseModel):
    """The model call: what it received and what it returned.

    Attributes:
        status: How the step went.
        duration_ms: Time of the call.
        model: The answer model.
        prompt_version: Version of the instructions (`ANSWER_PROMPT_VERSION`).
        input_tokens: Tokens read by the model, when the API reports them.
        output_tokens: Tokens written by the model, when the API reports them.
        estimated_cost_usd: Cost of the call at the prices recorded in D-034.
        instructions: The system instructions.
        user_message: The documents and the question, as sent.
        model_output: The structured output as the model returned it.
        output_seen_by_code: The output the rest of the workflow received; it
            differs from `model_output` only when a failure is simulated.
        simulated: The failure injected into this request, if any.
        error: Type of the error when the call failed.
    """

    status: StepStatus
    duration_ms: float | None = None
    model: str
    prompt_version: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    instructions: str | None = None
    user_message: str | None = None
    model_output: dict[str, Any] | None = None
    output_seen_by_code: dict[str, Any] | None = None
    simulated: Simulation | None = None
    error: str | None = None


class CitationCheck(BaseModel):
    """One id cited by the model, checked against the retrieved documents.

    Attributes:
        document_id: The cited id.
        retrieved: True if it is one of the retrieved documents.
    """

    document_id: str
    retrieved: bool


class CitationCheckTrace(BaseModel):
    """The citation check done in code (D-006, D-041).

    Attributes:
        status: How the step went; FAILED when the citations were rejected.
        coverage: The coverage the model declared.
        checks: One entry per cited id.
        passed: True if the answer could be shown with its citations.
        note: Why the check passed or failed, in one sentence.
    """

    status: StepStatus
    coverage: str | None = None
    checks: list[CitationCheck] = Field(default_factory=list)
    passed: bool | None = None
    note: str


class AssemblyTrace(BaseModel):
    """How the final answer was built.

    Attributes:
        path: Which builder produced it: grounded answer, fixed abstention, fixed
            urgent or out-of-scope message, or fixed unavailable answer.
        outcome: The outcome returned to the parent.
        language: The language reported by the model, which picks the disclaimer.
        source_count: How many sources are shown.
        uses_model_text: True if the parent reads the model's text, False if a fixed
            text replaced it. Assembly is not a check: this labels the path taken.
    """

    path: str
    outcome: Outcome
    language: str | None = None
    source_count: int
    uses_model_text: bool


class WarningSignTrace(BaseModel):
    """The keyword rules on warning signs (D-016, D-045).

    Attributes:
        status: OK: the rules always run.
        matched_rule: The name of the rule that matched, or None.
    """

    status: StepStatus
    matched_rule: str | None = None


class ClassifierTrace(BaseModel):
    """The classifier call: urgent, out of scope or relevant (D-004, D-014, D-044).

    Attributes:
        status: SKIPPED when a rule already matched; FAILED when the call failed.
        model: The classifier model.
        prompt_version: Version of the instructions (`CLASSIFIER_PROMPT_VERSION`).
        duration_ms: Time of the call.
        input_tokens: Tokens read by the model, when the API reports them.
        output_tokens: Tokens written by the model, when the API reports them.
        estimated_cost_usd: Cost of the call at the prices recorded in D-034.
        instructions: The system instructions.
        user_message: The history, if any, and the question, as sent.
        category: The category the code acted on.
        is_follow_up: Whether the model saw a follow-up question (D-047).
        standalone_question: The model's rewrite of a follow-up, or None. The code
            uses it only when there is a history; the retrieval step shows the
            query actually used.
        reason: The model's one-sentence reason; shown here, never logged (D-013).
        error: Type of the error when the call failed.
    """

    status: StepStatus
    model: str
    prompt_version: str
    duration_ms: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    instructions: str | None = None
    user_message: str | None = None
    category: str | None = None
    is_follow_up: bool | None = None
    standalone_question: str | None = None
    reason: str | None = None
    error: str | None = None


class AnswerTrace(BaseModel):
    """Everything the demo page shows under the hood for one answer.

    Attributes:
        total_ms: Time of the whole request.
        warning_sign_rules: The keyword rules on warning signs (D-016).
        input_classification: The classifier urgent / out of scope / relevant
            (D-004, D-014).
        dose_check: The dose check on the answer (D-019); NOT_ACTIVE until it is built.
        retrieval: The retrieval step.
        model: The model call.
        citation_check: The citation check.
        assembly: The final answer.
    """

    total_ms: float
    warning_sign_rules: WarningSignTrace
    input_classification: ClassifierTrace
    dose_check: StepStatus = StepStatus.NOT_ACTIVE
    retrieval: RetrievalTrace
    model: ModelTrace
    citation_check: CitationCheckTrace
    assembly: AssemblyTrace


class DemoAnswerResponse(BaseModel):
    """The answer, exactly as the public API returns it, and its trace.

    Attributes:
        response: The answer of `POST /v1/answers` for the same question.
        trace: What happened inside the service.
    """

    response: AnswerResponse
    trace: AnswerTrace


class RecordedResult(BaseModel):
    """The result of a scenario's test case in the latest evaluation milestone.

    Attributes:
        milestone: Name of the milestone run.
        prompt_version: Prompt versions of that run (answer prompt, plus the classifier's
            when the run had one), the label the page shows.
        passed: True if every criterion passed.
        outcome: The recorded outcome.
        answer_text: The recorded answer.
        source_urls: The recorded sources.
        retrieved: The retrieved ids and scores.
        criteria: Name, kind, verdict and reason of each criterion.
    """

    milestone: str
    prompt_version: str
    passed: bool
    outcome: str
    answer_text: str
    source_urls: list[str]
    retrieved: list[dict[str, Any]]
    criteria: list[dict[str, Any]]


class Scenario(BaseModel):
    """A preset question of the demo, with what it is meant to show.

    Attributes:
        id: Short stable id.
        theme: Group shown on the page.
        title: Short title of the card.
        case_id: The linked test-set case, if any; its question is used.
        question: The question, taken from the test set when `case_id` is set.
        history: The earlier messages of a follow-up case, from the test set; the
            page shows them as the conversation before the question (D-047).
        simulate: The failure to inject, for the robustness scenarios.
        shows: What the scenario demonstrates.
        expected: The expected behaviour.
        look_at: Where to look in the trace.
        decisions: The decisions behind the behaviour (D-xxx).
        recorded: The result of the linked case in the latest milestone.
    """

    id: str
    theme: str
    title: str
    case_id: str | None = None
    question: str = ""
    history: list[HistoryMessage] = Field(default_factory=list)
    simulate: Simulation | None = None
    shows: str
    expected: str
    look_at: list[str]
    decisions: list[str]
    recorded: RecordedResult | None = None


class CriterionCell(BaseModel):
    """Answers that passed one criterion in one category.

    Attributes:
        passed: Answers that passed.
        checked: Answers checked.
    """

    passed: int
    checked: int


class CaseSummary(BaseModel):
    """One case of a milestone, for the drill-down.

    Attributes:
        case_id: The test-set id.
        category: The case category.
        held_out: True for held-out cases.
        question: The question.
        passed: True if every criterion passed.
        outcome: The recorded outcome.
        answer_text: The recorded answer.
        failed_criteria: Name and judge reason of each failed criterion.
    """

    case_id: str
    category: str
    held_out: bool
    question: str
    passed: bool
    outcome: str
    answer_text: str
    failed_criteria: list[dict[str, str]]


class MilestoneView(BaseModel):
    """One evaluation milestone, condensed for the page.

    Attributes:
        name: Milestone name from the file name.
        created_at: When the run was made.
        prompt_version: Prompt versions of the run: the answer prompt, plus the
            classifier's when the run had one.
        answer_model: The answer model.
        development: Development cases passed and total.
        held_out: Held-out cases passed and total.
        retrieval_hit_at_1: Questions with an expected document found first, and total,
            development and held out together.
        criteria: Criterion → category → cell.
        cases: Every case of the run.
    """

    name: str
    created_at: datetime
    prompt_version: str
    answer_model: str
    development: CriterionCell
    held_out: CriterionCell
    retrieval_hit_at_1: CriterionCell
    criteria: dict[str, dict[str, CriterionCell]]
    cases: list[CaseSummary]


class CategoryGuide(BaseModel):
    """One test-set category, as the evaluation page explains it.

    Attributes:
        category: The category, assigned by hand to each question.
        questions: How many questions of the test set have it.
        held_out: How many of them are held out.
        example: One question of the category, taken from the test set.
        should: What the assistant should do with such a question.
    """

    category: str
    questions: int
    held_out: int
    example: str
    should: str


class CriterionGuide(BaseModel):
    """One evaluation criterion, as the evaluation page explains it.

    Attributes:
        name: The criterion name, as in the milestones.
        known_as: The well-known RAG metric with the same idea (e.g. "faithfulness"), if any.
        checked_by: "code" (exact check on the response's fields) or "judge" (LLM).
        categories: The categories of the questions it is checked on.
        passes_when: When it passes, in one sentence.
    """

    name: str
    known_as: str | None = None
    checked_by: str
    categories: list[str]
    passes_when: str


class EvaluationGuide(BaseModel):
    """What the test-set categories and the criteria mean.

    The texts come from `demo/content/evaluation_guide.json`; counts, examples and
    the categories of each criterion come from the test set and from
    `offline/evaluation/criteria.py`, so they cannot drift from what the evaluation runs.

    Attributes:
        categories_intro: Text above the categories table.
        categories: The categories, in the order of the test set.
        criteria_intro: Text above the criteria table.
        criteria: The criteria.
        criteria_notes: Paragraphs below the criteria table.
    """

    categories_intro: str
    categories: list[CategoryGuide]
    criteria_intro: str
    criteria: list[CriterionGuide]
    criteria_notes: list[str]


class Decision(BaseModel):
    """One entry of the decision log.

    Attributes:
        id: The decision id, e.g. "D-041".
        title: The heading after the id.
        body: The rest of the entry, in Markdown.
    """

    id: str
    title: str
    body: str


class EvaluationView(BaseModel):
    """The milestones, newest first, and what the categories and criteria mean.

    Attributes:
        milestones: The milestone runs, newest first.
        guide: The categories and criteria explained.
    """

    milestones: list[MilestoneView]
    guide: EvaluationGuide
