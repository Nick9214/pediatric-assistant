"""Store and load the document index on disk (D-024, D-026).

Two files, kept side by side and always written together:
- `documents.json`: metadata and text of each document, plus the embedding model;
- `embeddings.npy`: the vectors, one row per document, in the same order.
"""

from pathlib import Path

import numpy as np

from app.models import DocumentIndex

DOCUMENTS_FILE_NAME = "documents.json"
EMBEDDINGS_FILE_NAME = "embeddings.npy"
BUILD_INDEX_COMMAND = "uv run --env-file .env python -m app.commands.build_index"


def check_embeddings_match_documents(
    document_index: DocumentIndex, embeddings: np.ndarray
) -> None:
    """Check that there is exactly one vector per document.

    Args:
        document_index: Metadata and texts of the documents.
        embeddings: One row per document, same order as `document_index.documents`.

    Raises:
        ValueError: If the number of vectors and documents differ: rows would be
            matched to the wrong documents.
    """
    if embeddings.shape[0] != len(document_index.documents):
        raise ValueError(
            f"{embeddings.shape[0]} vectors for {len(document_index.documents)} documents."
        )


def save_document_index(
    document_index: DocumentIndex, embeddings: np.ndarray, index_dir: Path
) -> None:
    """Write the index files, replacing any previous version.

    Args:
        document_index: Metadata and texts of the documents.
        embeddings: One row per document, same order as `document_index.documents`.
        index_dir: Directory where the two files are written; created if missing.

    Raises:
        ValueError: If the number of vectors and documents differ.
    """
    check_embeddings_match_documents(document_index, embeddings)
    index_dir.mkdir(parents=True, exist_ok=True)
    (index_dir / DOCUMENTS_FILE_NAME).write_text(
        document_index.model_dump_json(indent=2), encoding="utf-8"
    )
    np.save(index_dir / EMBEDDINGS_FILE_NAME, embeddings)


def load_document_index(index_dir: Path) -> tuple[DocumentIndex, np.ndarray]:
    """Read the index files written by `save_document_index`.

    Args:
        index_dir: Directory containing the two files.

    Returns:
        The index metadata and the matrix of vectors, one row per document.

    Raises:
        FileNotFoundError: If a file is missing. The message gives the command that
            builds the index, the most likely first-run mistake.
        ValueError: If the number of vectors and documents differ.
    """
    documents_path = index_dir / DOCUMENTS_FILE_NAME
    embeddings_path = index_dir / EMBEDDINGS_FILE_NAME
    if not documents_path.is_file() or not embeddings_path.is_file():
        raise FileNotFoundError(
            f"Index not found in '{index_dir}'. Build it with: {BUILD_INDEX_COMMAND}"
        )
    document_index = DocumentIndex.model_validate_json(
        documents_path.read_text(encoding="utf-8")
    )
    embeddings = np.load(embeddings_path)
    check_embeddings_match_documents(document_index, embeddings)
    return document_index, embeddings


def check_index_matches_embedding_model(
    document_index: DocumentIndex, embedding_model: str
) -> None:
    """Check that questions will be embedded with the model that built the index.

    Vectors from different models live in different spaces: comparing them gives
    scores that look valid but mean nothing. A wrong model must stop the service,
    not degrade retrieval silently.

    Args:
        document_index: The loaded index metadata.
        embedding_model: The model named in the configuration.

    Raises:
        ValueError: If the two models differ.
    """
    if document_index.embedding_model != embedding_model:
        raise ValueError(
            f"The index was built with '{document_index.embedding_model}' but the "
            f"configuration uses '{embedding_model}'. Rebuild the index with: "
            f"{BUILD_INDEX_COMMAND}"
        )
