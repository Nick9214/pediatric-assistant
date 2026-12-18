"""Find the documents most similar to a question (exact search over the in-memory index, D-024)."""

import numpy as np
from openai import OpenAI

from app.functions.retrieval.embeddings import embed_texts
from app.models import DocumentIndex, RetrievedDocument


def rank_documents_by_similarity(
    question_embedding: np.ndarray,
    document_index: DocumentIndex,
    embeddings: np.ndarray,
    top_k: int,
) -> list[RetrievedDocument]:
    """Return the `top_k` documents closest to the question vector, best first.

    All vectors have unit length, so the dot product is the cosine similarity.
    Comparing the question with every document is exact and takes well under a
    millisecond for a corpus of this size: no approximate index is needed.

    Args:
        question_embedding: The question vector.
        document_index: The index metadata; documents are in the same order as the rows.
        embeddings: One row per document.
        top_k: How many documents to return; fewer if the index is smaller.

    Returns:
        The best documents with their scores, highest score first.
    """
    scores = embeddings @ question_embedding
    # Stable sort: documents with equal scores keep the order of the document list.
    best_rows = np.argsort(-scores, kind="stable")[:top_k]
    return [
        RetrievedDocument(document=document_index.documents[row], score=float(scores[row]))
        for row in best_rows
    ]


def retrieve_documents_for_question(
    client: OpenAI,
    embedding_model: str,
    question: str,
    document_index: DocumentIndex,
    embeddings: np.ndarray,
    top_k: int,
) -> list[RetrievedDocument]:
    """Embed the question and return the most similar documents.

    Args:
        client: The OpenAI client.
        embedding_model: Must be the model that built the index; the service checks
            this at startup.
        question: The parent's question.
        document_index: The index metadata.
        embeddings: One row per document.
        top_k: How many documents to return.

    Returns:
        The best documents with their scores, highest score first.

    Raises:
        openai.OpenAIError: If the embeddings call fails.
    """
    question_embedding = embed_texts(client, [question], embedding_model)[0]
    return rank_documents_by_similarity(question_embedding, document_index, embeddings, top_k)
