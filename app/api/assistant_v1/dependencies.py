"""FastAPI dependencies: hand the shared resources created at startup to the routes."""

from fastapi import Request

from app.tasks.assistant.answers_task import AnswersTask


def get_answers_task(request: Request) -> AnswersTask:
    """Return the AnswersTask created at service startup.

    Args:
        request: The current HTTP request, which gives access to the app state.

    Returns:
        The shared AnswersTask instance.
    """
    return request.app.state.answers_task
