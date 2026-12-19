"""Command: build the document index from the curated corpus (offline ingestion, D-003, D-035).

Run it from the repository root:
    uv run --env-file .env python -m offline.build_index

Steps: read and validate `data/corpus/sip_integrale.json` -> check the length of each
text -> embed all texts in one call -> write the index files the service loads.
"""

import logging
from datetime import UTC, datetime
from pathlib import Path

from openai import OpenAI

from app.core.config import load_assistant_settings
from app.core.logging import configure_logging
from app.functions.retrieval.document_index import save_document_index
from app.functions.retrieval.embeddings import embed_texts
from app.models import DocumentIndex
from offline.ingestion.corpus import build_indexed_document, load_corpus_sources
from offline.ingestion.token_limit import check_document_fits_embedding_limit, count_tokens

CORPUS_PATH = Path("data/corpus/sip_integrale.json")

logger = logging.getLogger(__name__)


def build_document_index(
    client: OpenAI,
    embedding_model: str,
    index_dir: Path,
    corpus_path: Path = CORPUS_PATH,
) -> DocumentIndex:
    """Build the index from the corpus and save it.

    Each document is embedded whole (D-027). Every document is checked before any
    API call, so a bad document stops the build without spending anything and
    without leaving a half-written index.

    Args:
        client: The OpenAI client.
        embedding_model: The embedding model name, from the configuration.
        index_dir: Directory where the index files are written, from the configuration.
        corpus_path: The corpus file.

    Returns:
        The saved index metadata.

    Raises:
        FileNotFoundError: If the corpus file is missing.
        pydantic.ValidationError: If a record is invalid or its text does not match
            its checksum.
        ValueError: If a page is not on a SIP or SIN website, or a text is too long
            to embed whole.
        openai.OpenAIError: If the embeddings call fails.

    Example:
        >>> index = build_document_index(OpenAI(), "text-embedding-3-large", Path("data/index"))  # doctest: +SKIP
        >>> [doc.id for doc in index.documents]  # doctest: +SKIP
        ['SIP-001', 'SIP-002', ...]
    """
    indexed_documents = []
    for source in load_corpus_sources(corpus_path):
        token_count = count_tokens(source.content)
        check_document_fits_embedding_limit(source.id, token_count)
        indexed_documents.append(build_indexed_document(source, token_count))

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
