"""Use cases of the demo page: a traced answer, the scenarios, the evaluation view, the decisions.

The traced answer runs the service's own `AnswersTask`, unchanged, with a client
that records the calls (see `demo/functions/recording_client.py`). The demo never
re-implements the answer workflow, so what the page shows is what the public
endpoint does.
"""

from time import perf_counter

from app.models import AnswerRequest
from app.tasks.assistant.answers_task import AnswersTask
from demo.functions.answer_trace import build_answer_trace
from demo.functions.decisions import load_decisions
from demo.functions.evaluation_view import build_evaluation_view
from demo.functions.recording_client import RecordingOpenAIClient
from demo.functions.scenarios import load_scenarios
from demo.models.demo_models import (
    Decision,
    DemoAnswerRequest,
    DemoAnswerResponse,
    EvaluationView,
    Scenario,
)


class DemoTask:
    """Serves the demo page. One instance shares the resources of the service's task."""

    def __init__(self, answers_task: AnswersTask) -> None:
        """Keep the service task, whose client, settings and index are reused.

        Args:
            answers_task: The task created at startup by the service.
        """
        self.answers_task = answers_task

    def answer_with_trace(self, request: DemoAnswerRequest) -> DemoAnswerResponse:
        """Answer a question as the public endpoint does, and return what happened inside.

        A new `AnswersTask` is built for each request around a recording client, so
        concurrent requests do not mix their records. Index and settings are shared.
        The trace is returned to the page and never logged: it holds the question
        and the answer (D-013).

        Args:
            request: The question, the earlier messages and, optionally, a failure
                to inject.

        Returns:
            The answer and its trace.

        Example:
            >>> demo_task.answer_with_trace(DemoAnswerRequest(question="Cos'è l'otite?")).trace.model.status  # doctest: +SKIP
            <StepStatus.OK: 'ok'>
        """
        recording_client = RecordingOpenAIClient(self.answers_task.client, request.simulate)
        traced_task = AnswersTask(
            recording_client,
            self.answers_task.settings,
            self.answers_task.document_index,
            self.answers_task.embeddings,
        )
        start = perf_counter()
        response = traced_task.answer_parent_question(
            AnswerRequest(question=request.question, history=request.history)
        )
        total_ms = (perf_counter() - start) * 1000
        trace = build_answer_trace(
            request.question,
            recording_client.record,
            response,
            self.answers_task,
            request.simulate,
            total_ms,
        )
        return DemoAnswerResponse(response=response, trace=trace)

    def list_scenarios(self) -> list[Scenario]:
        """Return the preset scenarios, with their test-set question and recorded result."""
        return load_scenarios()

    def read_evaluation(self) -> EvaluationView:
        """Return the evaluation milestones and what the categories and criteria mean."""
        return build_evaluation_view()

    def list_decisions(self) -> list[Decision]:
        """Return the entries of the decision log, opened from the D-xxx chips of the page."""
        return load_decisions()
