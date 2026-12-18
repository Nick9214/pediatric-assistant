"""Command: build the document index from the source PDFs (offline ingestion, D-003).

Run it from the repository root:
    uv run --env-file .env python -m app.commands.build_index

Steps: read `data/documents.toml` -> extract the text of each PDF in `data/raw/` ->
check its length -> embed all texts in one call -> write `data/index/`.
"""

import logging
from datetime import UTC, datetime
from pathlib import Path

from openai import OpenAI

from app.core.config import load_assistant_settings
from app.core.logging import configure_logging
from app.functions.ingestion.document_list import load_document_list
from app.functions.ingestion.pdf_text import extract_text_from_pdf
from app.functions.ingestion.token_limit import (
    check_document_fits_embedding_limit,
    count_tokens,
)
from app.functions.retrieval.document_index import save_document_index
from app.functions.retrieval.embeddings import embed_texts
from app.models import DocumentIndex, IndexedDocument

DOCUMENT_LIST_PATH = Path("data/documents.toml")
RAW_DIR = Path("data/raw")

logger = logging.getLogger(__name__)


def build_document_index(
    client: OpenAI,
    embedding_model: str,
    index_dir: Path,
    document_list_path: Path = DOCUMENT_LIST_PATH,
    raw_dir: Path = RAW_DIR,
) -> DocumentIndex:
    """Build the index from the listed PDFs and save it.

    Every document is checked before any API call, so a bad document stops the
    build without spending anything and without leaving a half-written index.

    Args:
        client: The OpenAI client.
        embedding_model: The embedding model name, from the configuration.
        index_dir: Directory where the index files are written, from the configuration.
        document_list_path: The hand-written document list.
        raw_dir: Directory containing the PDFs.

    Returns:
        The saved index metadata.

    Raises:
        FileNotFoundError: If the list or a listed PDF is missing.
        ValueError: If a PDF has no text or is too long to embed whole.
        openai.OpenAIError: If the embeddings call fails.

    Example:
        >>> index = build_document_index(OpenAI(), "text-embedding-3-large", Path("data/index"))  # doctest: +SKIP
        >>> [doc.id for doc in index.documents]  # doctest: +SKIP
        ['sip-gastroenterite-acuta', ...]
    """
    indexed_documents = []
    for entry in load_document_list(document_list_path):
        text = extract_text_from_pdf(raw_dir / entry.file)
        token_count = count_tokens(text)
        check_document_fits_embedding_limit(entry.id, token_count)
        indexed_documents.append(
            IndexedDocument(**entry.model_dump(), text=text, token_count=token_count)
        )

    embeddings = embed_texts(client, [doc.text for doc in indexed_documents], embedding_model)
    document_index = DocumentIndex(
        embedding_model=embedding_model,
        created_at=datetime.now(UTC),
        documents=indexed_documents,
    )
    save_document_index(document_index, embeddings, index_dir)
    return document_index


def main() -> None:
    """Entry point: load the configuration, build the index, report what was indexed."""
    settings = load_assistant_settings()
    configure_logging(settings.log_level)
    # The client reads OPENAI_API_KEY from the environment and fails if it is missing.
    document_index = build_document_index(
        OpenAI(), settings.embedding_model, settings.index_dir
    )
    for document in document_index.documents:
        logger.info("Indexed %s (%d tokens)", document.id, document.token_count)
    logger.info(
        "Index written to %s: %d documents, model %s",
        settings.index_dir,
        len(document_index.documents),
        document_index.embedding_model,
    )


if __name__ == "__main__":
    main()
