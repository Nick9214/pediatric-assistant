"""Load the curated corpus: one JSON file with the cleaned text of each source page (D-035).

The file was prepared outside this repository: pages chosen as parent-facing and
single-topic, already converted to Markdown, each with a SHA-256 of its text. This
module reads it as data: no field is ever treated as an instruction.
"""

import hashlib
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, model_validator

from app.models import IndexedDocument

# The only publishers the challenge allows, recognised by the host of the page.
PUBLISHER_BY_HOST: dict[str, Literal["SIP", "SIN"]] = {
    "sip.it": "SIP",
    "www.sip.it": "SIP",
    "sin-neonatologia.it": "SIN",
    "www.sin-neonatologia.it": "SIN",
}


class CorpusSource(BaseModel):
    """One record of the corpus file, with only the fields the index needs.

    Other fields are ignored on purpose: `domanda` is kept for evaluating retrieval
    and must never reach the embeddings, and the editorial notes of the selection
    (`motivo`, `confronto`, `esito`, ...) are not content.

    Attributes:
        id: Stable identifier, e.g. `SIP-021`; the model cites documents by it.
        titolo: Title of the page.
        anno_pagina: Year of publication, missing for some pages.
        pagina: The page on the society's website, cited in the answers.
        formato: Format of the original: an HTML page or a PDF.
        url_finale: Final address of the original, the PDF itself for PDFs.
        content: Cleaned text in Markdown, complete.
        sha256: SHA-256 of `content`, written when the corpus was prepared.
    """

    id: str
    titolo: str
    anno_pagina: int | None
    pagina: str
    formato: Literal["HTML", "PDF"]
    url_finale: str
    content: str = Field(min_length=1)
    sha256: str

    @model_validator(mode="after")
    def require_content_matching_checksum(self) -> "CorpusSource":
        """Reject a text changed since the corpus was prepared, by hand or by an encoding error."""
        actual = hashlib.sha256(self.content.encode("utf-8")).hexdigest()
        if actual != self.sha256.lower():
            raise ValueError(f"Content of '{self.id}' does not match its SHA-256.")
        return self


class CorpusFile(BaseModel):
    """The corpus file: the sources are in `fonti`; `info` is a free description.

    Attributes:
        fonti: The source records; ids must be unique.
    """

    fonti: list[CorpusSource] = Field(min_length=1)

    @model_validator(mode="after")
    def require_unique_ids(self) -> "CorpusFile":
        """Reject duplicate ids, which would make citations ambiguous."""
        ids = [source.id for source in self.fonti]
        duplicates = sorted({source_id for source_id in ids if ids.count(source_id) > 1})
        if duplicates:
            raise ValueError(f"Duplicate document ids: {', '.join(duplicates)}.")
        return self


def load_corpus_sources(corpus_path: Path) -> list[CorpusSource]:
    """Read and validate the corpus file.

    Args:
        corpus_path: Path of the JSON file.

    Returns:
        The validated records, in file order.

    Raises:
        FileNotFoundError: If the file does not exist.
        pydantic.ValidationError: If a record is invalid, a text does not match its
            checksum, or two records share an id; the message names the record.
    """
    return CorpusFile.model_validate_json(corpus_path.read_text(encoding="utf-8")).fonti


def find_publisher_for_page(source: CorpusSource) -> Literal["SIP", "SIN"]:
    """Tell which society published a page, from the host of its address.

    Args:
        source: The corpus record.

    Returns:
        "SIP" or "SIN".

    Raises:
        ValueError: If the page is not on a SIP or SIN website: the assistant may only
            use those sources.
    """
    host = urlparse(source.pagina).hostname
    if host not in PUBLISHER_BY_HOST:
        raise ValueError(f"Document '{source.id}' is not on a SIP or SIN website: {host}.")
    return PUBLISHER_BY_HOST[host]


def build_indexed_document(source: CorpusSource, token_count: int) -> IndexedDocument:
    """Turn a corpus record into a document of the index.

    Args:
        source: The validated corpus record.
        token_count: Length of its text in embedding-model tokens.

    Returns:
        The document with the fields the service needs to retrieve and cite it.

    Raises:
        ValueError: If the page is not on a SIP or SIN website.
    """
    return IndexedDocument(
        id=source.id,
        title=source.titolo,
        publisher=find_publisher_for_page(source),
        year=source.anno_pagina,
        page_url=source.pagina,
        # Kept for traceability: the PDF behind the page, when the source is a PDF.
        pdf_url=source.url_finale if source.formato == "PDF" else None,
        text=source.content,
        token_count=token_count,
    )
