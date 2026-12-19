"""Demo endpoints: a traced answer, the scenarios, the evaluation view, the decisions.

Served only by the demo entry point (`demo/main_demo.py`), never by the service.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from demo.models.demo_models import (
    Decision,
    DemoAnswerRequest,
    DemoAnswerResponse,
    EvaluationView,
    Scenario,
)
from demo.tasks.demo_task import DemoTask

router = APIRouter(tags=["demo"])


def get_demo_task(request: Request) -> DemoTask:
    """Return a DemoTask around the AnswersTask created at service startup.

    Args:
        request: The current HTTP request, which gives access to the app state.

    Returns:
        A DemoTask; it holds nothing of its own, so building one per request is cheap.
    """
    return DemoTask(request.app.state.answers_task)


@router.post("/answers", response_model=DemoAnswerResponse)
def create_traced_answer(
    request: DemoAnswerRequest, demo_task: Annotated[DemoTask, Depends(get_demo_task)]
) -> DemoAnswerResponse:
    """Answer a question and return the trace of the workflow."""
    return demo_task.answer_with_trace(request)


@router.get("/scenarios", response_model=list[Scenario])
def list_scenarios(demo_task: Annotated[DemoTask, Depends(get_demo_task)]) -> list[Scenario]:
    """Return the preset scenarios."""
    return demo_task.list_scenarios()


@router.get("/evaluation", response_model=EvaluationView)
def read_evaluation(demo_task: Annotated[DemoTask, Depends(get_demo_task)]) -> EvaluationView:
    """Return the evaluation milestones and their history."""
    return demo_task.read_evaluation()


@router.get("/decisions", response_model=list[Decision])
def list_decisions(demo_task: Annotated[DemoTask, Depends(get_demo_task)]) -> list[Decision]:
    """Return the entries of the decision log."""
    return demo_task.list_decisions()
