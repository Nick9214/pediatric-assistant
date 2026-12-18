"""Use case: answer a parent's question.

This is where the workflow of D-002 is orchestrated, one step per increment:
classification, retrieval, answer generation, citation and dose checks. The task
only calls functions in `app/functions/`; it does not implement logic itself.
"""

import logging

import numpy as np
from openai import OpenAI

from app.core.config import AssistantSettings
from app.functions.answering.placeholder_answer import build_placeholder_answer
from app.functions.retrieval.document_search import retrieve_documents_for_question
from app.models import AnswerRequest, AnswerResponse, DocumentIndex

logger = logging.getLogger(__name__)


class AnswersTask:
    """Answers parents' questions.

    One instance is created at service startup and shared by all requests
    (see `app/main_assistant.py`). It holds the resources loaded once: the OpenAI
    client, the settings and the document index.
    """

    def __init__(
        self,
        client: OpenAI,
        settings: AssistantSettings,
        document_index: DocumentIndex,
        embeddings: np.ndarray,
    ) -> None:
        """Keep the shared resources.

        Args:
            client: The OpenAI client.
            settings: The service settings (embedding model, top-k).
            document_index: The index metadata, checked against the embedding model.
            embeddings: One row per document of `document_index`.
        """
        self.client = client
        self.settings = settings
        self.document_index = document_index
        self.embeddings = embeddings

    def answer_parent_question(self, request: AnswerRequest) -> AnswerResponse:
        """Answer one question.

        Step 2: retrieves the most similar documents and logs them, then still
        returns the fixed placeholder answer. Step 3 will answer from the documents.

        Args:
            request: The parent's question.

        Returns:
            The answer to show to the parent.

        Raises:
            openai.OpenAIError: If embedding the question fails.

        Example:
            >>> task = AnswersTask(OpenAI(), settings, document_index, embeddings)  # doctest: +SKIP
            >>> task.answer_parent_question(AnswerRequest(question="Cos'è l'otite?")).outcome  # doctest: +SKIP
            <Outcome.NOT_COVERED: 'not_covered'>
        """
        # Log the length only, never the text (D-013).
        logger.info("Answering a question of %d characters", len(request.question))
        retrieved_documents = retrieve_documents_for_question(
            self.client,
            self.settings.embedding_model,
            request.question,
            self.document_index,
            self.embeddings,
            self.settings.retrieval_top_k,
        )
        # Document ids and scores carry no personal data; they let us check
        # retrieval by hand until the answer uses the documents.
        logger.info(
            "Retrieved documents: %s",
            ", ".join(f"{item.document.id} ({item.score:.3f})" for item in retrieved_documents),
        )
        return build_placeholder_answer()
