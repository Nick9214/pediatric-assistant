"""Tests of the ingestion: document list, text cleaning, index build. No network calls."""

import json
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from app.commands import build_index
from app.functions.ingestion.document_list import load_document_list
from app.functions.ingestion.pdf_text import clean_extracted_text
from tests.fakes import FakeEmbeddingsClient

VALID_ENTRY = """
[[documents]]
id = "sip-otite"
title = "L'otite media acuta"
publisher = "SIP"
year = 2019
pdf_url = "https://example.org/otite.pdf"
file = "otite.pdf"
"""


def write_document_list(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "documents.toml"
    path.write_text(content, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "content",
    [
        VALID_ENTRY + VALID_ENTRY,
        VALID_ENTRY.replace('pdf_url = "https://example.org/otite.pdf"', ""),
    ],
    ids=["duplicate_id", "no_link"],
)
def test_document_list_rejects_invalid_entries(tmp_path: Path, content: str) -> None:
    with pytest.raises(ValidationError):
        load_document_list(write_document_list(tmp_path, content))


def test_clean_extracted_text_normalises_whitespace() -> None:
    raw = "  Febbre   alta \n\n\n\n  cosa  fare? \t\n"

    assert clean_extracted_text(raw) == "Febbre alta\n\ncosa fare?"


def test_build_document_index_writes_aligned_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Replace PDF reading and token counting: they need real files and a download.
    monkeypatch.setattr(build_index, "extract_text_from_pdf", lambda path: f"text of {path.name}")
    monkeypatch.setattr(build_index, "count_tokens", lambda text: 10)
    two_entries = VALID_ENTRY + VALID_ENTRY.replace("sip-otite", "sip-stipsi")

    build_index.build_document_index(
        client=FakeEmbeddingsClient(),
        embedding_model="fake-model",
        document_list_path=write_document_list(tmp_path, two_entries),
        raw_dir=tmp_path,
        index_dir=tmp_path / "index",
    )

    saved = json.loads((tmp_path / "index" / "documents.json").read_text(encoding="utf-8"))
    vectors = np.load(tmp_path / "index" / "embeddings.npy")
    assert saved["embedding_model"] == "fake-model"
    assert [doc["id"] for doc in saved["documents"]] == ["sip-otite", "sip-stipsi"]
    # Row i belongs to document i, even though the fake API answered out of order.
    assert vectors.tolist() == [[0.0, 1.0], [1.0, 1.0]]
