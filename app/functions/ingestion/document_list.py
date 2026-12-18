"""Read the hand-written list of documents that make up the knowledge base."""

import tomllib
from pathlib import Path

from app.models import DocumentEntry, DocumentList


def load_document_list(document_list_path: Path) -> list[DocumentEntry]:
    """Read and validate the document list.

    Args:
        document_list_path: Path to the TOML file (normally `data/documents.toml`).

    Returns:
        The listed documents, in file order.

    Raises:
        FileNotFoundError: If the file does not exist.
        pydantic.ValidationError: If an entry is invalid (missing field, no link,
            duplicate id).
    """
    with document_list_path.open("rb") as document_list_file:
        return DocumentList.model_validate(tomllib.load(document_list_file)).documents
