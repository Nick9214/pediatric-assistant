"""Use case: answer a parent's question.

This is where the workflow of D-002 is orchestrated, one step per increment:
classification, retrieval, answer generation, citation and dose checks. The task
only calls functions in `app/functions/`; it does not implement logic itself.
"""

import logging

import numpy as np
from openai import OpenAI, OpenAIError

from app.core.config import AssistantSettings
from app.functions.answering.answer_sources import build_sources_for_documents
from app.functions.answering.baseline_answer import generate_baseline_answer
from app.functions.answering.unavailable_answer import build_unavailable_answer
from app.functions.retrieval.document_search import retrieve_documents_for_question
from app.models import AnswerRequest, AnswerResponse, DocumentIndex, Outcome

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
            settings: The service settings (models, top-k).
            document_index: The index metadata, checked against the embedding model.
            embeddings: One row per document of `document_index`.
        """
        self.client = client
        self.settings = settings
        self.document_index = document_index
        self.embeddings = embeddings

    def answer_parent_question(self, request: AnswerRequest) -> AnswerResponse:
        """Answer one question.

        Step 3, naive RAG baseline (D-002 B): retrieve the closest documents, let the
        model answer from them with one call, and cite every retrieved document.
        Nothing checks the answer yet, and the outcome is always ANSWERED unless a
        model call fails: the baseline has no way to abstain or to flag urgency in
        code. The evaluation of step 4 measures exactly these limits.

        Args:
            request: The parent's question.

        Returns:
            The answer to show to the parent, or the fixed UNAVAILABLE answer if a
            call to OpenAI fails.

        Example:
            >>> task = AnswersTask(OpenAI(), settings, document_index, embeddings)  # doctest: +SKIP
            >>> task.answer_parent_question(AnswerRequest(question="Cos'è l'otite?")).outcome  # doctest: +SKIP
            <Outcome.ANSWERED: 'answered'>
        """
        # Log the length only, never the text (D-013).
        logger.info("Answering a question of %d characters", len(request.question))
        try:
            retrieved_documents = retrieve_documents_for_question(
                self.client,
                self.settings.embedding_model,
                request.question,
                self.document_index,
                self.embeddings,
                self.settings.retrieval_top_k,
            )
            # Document ids and scores carry no personal data; they help analyse errors.
            logger.info(
                "Retrieved documents: %s",
                ", ".join(f"{item.document.id} ({item.score:.3f})" for item in retrieved_documents),
            )
            answer_text = generate_baseline_answer(
                self.client, self.settings.answer_model, request.question, retrieved_documents
            )
        except OpenAIError as error:
            # Log the error type only: messages from the API may echo the input.
            logger.error("OpenAI call failed: %s", type(error).__name__)
            return build_unavailable_answer()

        return AnswerResponse(
            outcome=Outcome.ANSWERED,
            text=answer_text,
            # The baseline cannot tell which documents the model used, so it cites
            # all the retrieved ones. Step 5 cites only those the model names.
            sources=build_sources_for_documents(
                [item.document for item in retrieved_documents]
            ),
        )
