"""Test doubles shared by several test modules. No network calls."""

import re
from datetime import UTC, datetime
from types import SimpleNamespace

from app.models import (
    Coverage,
    DocumentIndex,
    GroundedAnswer,
    IndexedDocument,
    InputCategory,
    InputClassification,
)

FAKE_ANSWER_TEXT = "Risposta scritta dal modello finto."


class FakeOpenAIClient:
    """Stands in for the OpenAI client, for embeddings and answers.

    Embeddings: the input at position p gets the vector [p, 1.0], and the items are
    returned out of order; a single question therefore gets [0.0, 1.0].
    Classification: always relevant and not a follow-up, so the question goes on
    to retrieval as written.
    Answers (structured): FAKE_ANSWER_TEXT, covered, citing the first document of
    the message, in Italian.
    Other structured outputs (the judge): always a passing verdict.
    """

    def __init__(self, **client_options: object) -> None:
        # Accepts the options of the real client (e.g. timeout) and ignores them.
        self.embeddings = SimpleNamespace(create=self.create_embeddings)
        self.responses = SimpleNamespace(parse=self.parse_response)

    def create_embeddings(self, model: str, input: list[str]) -> SimpleNamespace:
        items = [
            SimpleNamespace(index=position, embedding=[float(position), 1.0])
            for position in range(len(input))
        ]
        return SimpleNamespace(data=list(reversed(items)))

    def parse_response(
        self, model: str, input: list[dict[str, str]], text_format: type, **options: object
    ) -> SimpleNamespace:
        if text_format is InputClassification:
            classification = InputClassification(
                reason="Fake classification.",
                is_follow_up=False,
                standalone_question=None,
                category=InputCategory.RELEVANT,
            )
            return SimpleNamespace(output_parsed=classification)
        if text_format is GroundedAnswer:
            # Documents are sent as <document id="..."> tags, best first.
            first_id = re.search(r'<document id="([^"]+)"', input[-1]["content"]).group(1)
            answer = GroundedAnswer(
                answer=FAKE_ANSWER_TEXT,
                coverage=Coverage.COVERED,
                used_document_ids=[first_id],
                language="it",
            )
            return SimpleNamespace(output_parsed=answer)
        return SimpleNamespace(output_parsed=text_format(passed=True, reason="Fake verdict."))


def build_fake_document_index(document_ids: list[str], embedding_model: str) -> DocumentIndex:
    """Build an index of minimal documents with the given ids, in that order."""
    documents = [
        IndexedDocument(
            id=document_id,
            title=f"Title of {document_id}",
            publisher="SIP",
            year=2020,
            page_url=f"https://example.org/{document_id}",
            text=f"Text of {document_id}",
            token_count=10,
        )
        for document_id in document_ids
    ]
    return DocumentIndex(
        embedding_model=embedding_model, created_at=datetime.now(UTC), documents=documents
    )
