"""Entry point of the assistant service.

Run it from the repository root (the OpenAI key is read from `.env`):
    uv run --env-file .env uvicorn app.main_assistant:app --port 8000

This module only wires things together: it loads the configuration, creates the
shared resources at startup, mounts the version 1 routes and exposes `/health`.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from openai import OpenAI

from app.api.assistant_v1.api import api_router
from app.core.config import load_assistant_settings
from app.core.logging import configure_logging
from app.functions.retrieval.document_index import (
    check_index_matches_embedding_model,
    load_document_index,
)
from app.tasks.assistant.answers_task import AnswersTask

logger = logging.getLogger(__name__)

# Seconds before an OpenAI call is abandoned. The SDK default is ten minutes, far
# too long for a parent waiting for an answer; on timeout the task returns the
# fixed UNAVAILABLE answer.
OPENAI_TIMEOUT_SECONDS = 30.0


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create the shared resources once, at startup.

    Resources live in `app.state` and reach the routes through
    `app/api/assistant_v1/dependencies.py`. A missing index, an index built with
    another embedding model or a missing OpenAI key stop the service here, with a
    clear message, instead of failing on the first question.

    Args:
        app: The FastAPI application.

    Yields:
        Control to the running application.
    """
    settings = load_assistant_settings()
    configure_logging(settings.log_level)
    document_index, embeddings = load_document_index(settings.index_dir)
    check_index_matches_embedding_model(document_index, settings.embedding_model)
    logger.info(
        "Loaded index: %d documents, model %s",
        len(document_index.documents),
        document_index.embedding_model,
    )
    # The client reads OPENAI_API_KEY from the environment and fails if it is missing.
    app.state.answers_task = AnswersTask(
        OpenAI(timeout=OPENAI_TIMEOUT_SECONDS), settings, document_index, embeddings
    )
    yield


app = FastAPI(title="PALM pediatric assistant", version="0.1.0", lifespan=lifespan)
app.include_router(api_router, prefix="/v1")


@app.get("/health")
def read_health() -> dict[str, str]:
    """Report that the service is up.

    Returns:
        A fixed status payload.
    """
    return {"status": "ok"}
