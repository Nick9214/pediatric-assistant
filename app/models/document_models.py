"""Models of the knowledge base: the hand-written document list and the built index."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class DocumentEntry(BaseModel):
    """One document of the knowledge base, as written in `data/documents.toml`.

    Listing a document records the human judgement that it is short and about a
    single topic (D-027).

    Attributes:
        id: Stable identifier, lowercase letters, digits and dashes; the model will
            cite documents by this id (D-006).
        title: Title of the document.
        publisher: The scientific society that published it.
        year: Year of publication, used to flag dated content.
        page_url: The page on the society's website that presents the document.
        pdf_url: Direct link to the PDF.
        file: File name of the PDF inside `data/raw/`.
    """

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    title: str
    publisher: Literal["SIP", "SIN"]
    year: int
    page_url: str | None = None
    pdf_url: str | None = None
    file: str

    @model_validator(mode="after")
    def require_at_least_one_url(self) -> "DocumentEntry":
        """Reject a document without any link: every answer must link its sources."""
        if self.page_url is None and self.pdf_url is None:
            raise ValueError(f"Document '{self.id}' needs a page_url or a pdf_url.")
        return self


class DocumentList(BaseModel):
    """The content of `data/documents.toml`.

    Attributes:
        documents: The listed documents; ids must be unique.
    """

    documents: list[DocumentEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def require_unique_ids(self) -> "DocumentList":
        """Reject duplicate ids, which would make citations ambiguous."""
        ids = [document.id for document in self.documents]
        duplicates = sorted({doc_id for doc_id in ids if ids.count(doc_id) > 1})
        if duplicates:
            raise ValueError(f"Duplicate document ids: {', '.join(duplicates)}.")
        return self


class IndexedDocument(DocumentEntry):
    """A document with its extracted text, ready to be embedded.

    Attributes:
        text: Text extracted from the PDF.
        token_count: Length of the text in embedding-model tokens.
    """

    text: str
    token_count: int


class DocumentIndex(BaseModel):
    """Metadata and texts of the built index, saved as `data/index/documents.json`.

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
