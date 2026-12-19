"""Models of the built index: what the offline build writes and the service loads.

These models are the contract between `offline/` and the service, so they live in
`app/` and are imported by both.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class IndexedDocument(BaseModel):
    """A document of the knowledge base, embedded whole (D-027).

    Attributes:
        id: Stable identifier from the corpus (e.g. `SIP-021`); the model will cite
            documents by this id (D-006).
        title: Title of the document.
        publisher: The scientific society that published it.
        year: Year of publication, used to flag dated content; missing for some pages.
        page_url: The page on the society's website, the link shown to parents.
        pdf_url: The PDF behind the page, when the source is a PDF; kept for traceability.
        text: Full text of the document, in Markdown.
        token_count: Length of the text in embedding-model tokens.
    """

    id: str
    title: str
    publisher: Literal["SIP", "SIN"]
    year: int | None
    page_url: str
    pdf_url: str | None = None
    text: str
    token_count: int


class DocumentIndex(BaseModel):
    """Metadata and texts of the built index, saved as `documents.json`.

    The vectors are saved separately (`embeddings.npy`), one row per document, in
    the same order as `documents`.

    Attributes:
        embedding_model: The model that produced the vectors. Questions must be
            embedded with the same model, or similarities are meaningless.
        created_at: When the index was built.
        documents: The indexed documents.
    """

    embedding_model: str
    created_at: datetime
    documents: list[IndexedDocument]


class RetrievedDocument(BaseModel):
    """A document found for a question, with its similarity score.

    Attributes:
        document: The indexed document.
        score: Cosine similarity between the question and the document, from -1 to 1.
            Different documents on the same domain already score around 0.5-0.7
            against each other, so a score is only meaningful compared with others.
    """

    document: IndexedDocument
    score: float
