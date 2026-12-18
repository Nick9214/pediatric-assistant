"""Test doubles shared by several test modules. No network calls."""

from datetime import UTC, datetime
from types import SimpleNamespace

from app.models import DocumentIndex, IndexedDocument


class FakeEmbeddingsClient:
    """Stands in for the OpenAI client: returns one fixed vector per input, out of order.

    The input at position p gets the vector [p, 1.0]; a single question therefore
    gets [0.0, 1.0].
    """

    def __init__(self) -> None:
        self.embeddings = SimpleNamespace(create=self.create_embeddings)

    def create_embeddings(self, model: str, input: list[str]) -> SimpleNamespace:
        items = [
            SimpleNamespace(index=position, embedding=[float(position), 1.0])
            for position in range(len(input))
        ]
        return SimpleNamespace(data=list(reversed(items)))


def build_fake_document_index(document_ids: list[str], embedding_model: str) -> DocumentIndex:
    """Build an index of minimal documents with the given ids, in that order."""
    documents = [
        IndexedDocument(
            id=document_id,
            title=f"Title of {document_id}",
            publisher="SIP",
            year=2020,
            pdf_url=f"https://example.org/{document_id}.pdf",
            file=f"{document_id}.pdf",
            text=f"Text of {document_id}",
            token_count=10,
        )
        for document_id in document_ids
    ]
    return DocumentIndex(
        embedding_model=embedding_model, created_at=datetime.now(UTC), documents=documents
    )
