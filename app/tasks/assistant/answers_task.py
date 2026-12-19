"""Use case: answer a parent's question.

This is where the workflow of D-002 is orchestrated, one step per increment:
classification, retrieval, answer generation, citation and dose checks. The task
only calls functions in `app/functions/`; it does not implement logic itself.
"""

import logging

import numpy as np
from openai import OpenAI, OpenAIError

from app.core.config import AssistantSettings
from app.functions.answering.answer_assembly import (
    build_abstention_response,
    build_grounded_response,
    validate_answer_citations,
)
from app.functions.answering.grounded_answer import generate_grounded_answer
from app.functions.answering.unavailable_answer import build_unavailable_answer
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

        Step 5, grounding (D-002 A, D-006, D-007): retrieve the closest documents; the
        model answers from them as structured output, stating whether they cover the
        question and which ones it used; the code checks the cited ids against the
        retrieved documents and builds the answer, with the disclaimer (D-020).
        - covered or partially covered, valid citations: ANSWERED, citing only the
          documents the model used (D-039);
        - not covered: NOT_COVERED with the model's text and no sources;
        - citations that fail the check: NOT_COVERED with a fixed text.
        Urgency is not checked in code yet (step 6): the prompt asks the model to
        open with 112 or the pediatrician.

        Args:
            request: The parent's question.

        Returns:
            The answer to show to the parent, or the fixed UNAVAILABLE answer if a
            call to OpenAI fails or the model returns no valid structured answer.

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
            grounded_answer = generate_grounded_answer(
                self.client, self.settings.answer_model, request.question, retrieved_documents
            )
        except (OpenAIError, ValueError) as error:
            # ValueError: the model's output was invalid or missing (a refusal). Like
            # a failed call, it gets the fixed UNAVAILABLE answer, never an HTTP 500
            # (D-030). Log the error type only: messages may echo the input.
            logger.error("Model call failed: %s", type(error).__name__)
            return build_unavailable_answer()

        # Coverage, ids and language code carry no personal data.
        logger.info(
            "Model answer: coverage %s, cited %s, language %s",
            grounded_answer.coverage,
            grounded_answer.used_document_ids,
            grounded_answer.language,
        )
        cited_documents = validate_answer_citations(grounded_answer, retrieved_documents)
        if cited_documents is None:
            logger.warning("Citation check failed: answer replaced by the fixed abstention")
            return build_abstention_response(grounded_answer.language)
        return build_grounded_response(grounded_answer, cited_documents)
