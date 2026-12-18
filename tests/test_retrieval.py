"""Tests of the retrieval: ranking documents for a question. No network calls."""

import numpy as np

from app.functions.retrieval.document_search import retrieve_documents_for_question
from tests.fakes import FakeEmbeddingsClient, build_fake_document_index


def test_retrieval_returns_top_k_documents_best_first() -> None:
    document_index = build_fake_document_index(["far", "close", "middle"], "fake-model")
    # The fake client embeds the question as [0, 1]: scores are 0.0, 1.0 and 0.6.
    embeddings = np.array([[1.0, 0.0], [0.0, 1.0], [0.8, 0.6]], dtype=np.float32)

    retrieved = retrieve_documents_for_question(
        FakeEmbeddingsClient(), "fake-model", "domanda", document_index, embeddings, top_k=2
    )

    assert [item.document.id for item in retrieved] == ["close", "middle"]
    assert [round(item.score, 3) for item in retrieved] == [1.0, 0.6]
