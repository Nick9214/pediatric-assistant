"""Test doubles shared by several test modules. No network calls."""

from datetime import UTC, datetime
from types import SimpleNamespace

from app.models import DocumentIndex, IndexedDocument

FAKE_ANSWER_TEXT = "Risposta scritta dal modello finto."


class FakeOpenAIClient:
    """Stands in for the OpenAI client, for embeddings and answers.

    Embeddings: the input at position p gets the vector [p, 1.0], and the items are
    returned out of order; a single question therefore gets [0.0, 1.0].
    Answers: always FAKE_ANSWER_TEXT.
    """

    def __init__(self, **client_options: object) -> None:
        # Accepts the options of the real client (e.g. timeout) and ignores them.
        self.embeddings = SimpleNamespace(create=self.create_embeddings)
        self.responses = SimpleNamespace(create=self.create_response)

    def create_embeddings(self, model: str, input: list[str]) -> SimpleNamespace:
        items = [
            SimpleNamespace(index=position, embedding=[float(position), 1.0])
            for position in range(len(input))
        ]
        return SimpleNamespace(data=list(reversed(items)))

    def create_response(self, model: str, input: list[dict[str, str]]) -> SimpleNamespace:
        return SimpleNamespace(output_text=FAKE_ANSWER_TEXT)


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
