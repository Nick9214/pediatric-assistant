"""Answers endpoint: receives a question, calls the task, returns the answer."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.assistant_v1.dependencies import get_answers_task
from app.models import AnswerRequest, AnswerResponse
from app.tasks.assistant.answers_task import AnswersTask

router = APIRouter()


@router.post("/answers", response_model=AnswerResponse)
def create_answer(
    request: AnswerRequest,
    answers_task: Annotated[AnswersTask, Depends(get_answers_task)],
) -> AnswerResponse:
    """Answer a parent's question.

    Invalid input (blank or longer than 1000 characters) is rejected by FastAPI
    with HTTP 422 before this function runs.

    Args:
        request: The parent's question.
        answers_task: The shared task, injected by FastAPI.

    Returns:
        The answer to show to the parent.
    """
    return answers_task.answer_parent_question(request)
