"""Tests of the offline ingestion: corpus validation and index build. No network calls."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from offline import build_index
from offline.ingestion.corpus import load_corpus_sources
from tests.fakes import FakeOpenAIClient


def build_corpus_record(source_id: str, content: str) -> dict[str, object]:
    """A corpus record with a correct checksum and the fields the loader reads."""
    return {
        "id": source_id,
        "titolo": f"Title of {source_id}",
        "anno_pagina": 2020,
        "pagina": f"https://sip.it/{source_id.lower()}/",
        "formato": "HTML",
        "url_finale": f"https://sip.it/{source_id.lower()}/",
        "content": content,
        "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        # Evaluation question: must be ignored by the index.
        "domanda": "Domanda di valutazione?",
    }


def write_corpus(tmp_path: Path, records: list[dict[str, object]]) -> Path:
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps({"info": [], "fonti": records}), encoding="utf-8")
    return path


def test_corpus_rejects_duplicate_ids(tmp_path: Path) -> None:
    records = [build_corpus_record("SIP-001", "# A"), build_corpus_record("SIP-001", "# B")]

    with pytest.raises(ValidationError, match="SIP-001"):
        load_corpus_sources(write_corpus(tmp_path, records))


def test_corpus_rejects_text_that_does_not_match_its_checksum(tmp_path: Path) -> None:
    record = build_corpus_record("SIP-001", "# Febbre")
    record["content"] = "# Febbre alta"

    with pytest.raises(ValidationError, match="SHA-256"):
        load_corpus_sources(write_corpus(tmp_path, [record]))


def test_build_document_index_writes_aligned_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Token counting needs a one-time download of the encoding: replace it.
    monkeypatch.setattr(build_index, "count_tokens", lambda text: 10)
    records = [build_corpus_record("SIP-001", "# Otite"), build_corpus_record("SIP-002", "# Stipsi")]

    build_index.build_document_index(
        client=FakeOpenAIClient(),
        embedding_model="fake-model",
        index_dir=tmp_path / "index",
        corpus_path=write_corpus(tmp_path, records),
    )

    saved = json.loads((tmp_path / "index" / "documents.json").read_text(encoding="utf-8"))
    vectors = np.load(tmp_path / "index" / "embeddings.npy")
    assert saved["embedding_model"] == "fake-model"
    assert [doc["id"] for doc in saved["documents"]] == ["SIP-001", "SIP-002"]
    assert [doc["publisher"] for doc in saved["documents"]] == ["SIP", "SIP"]
    # The evaluation question never reaches the index.
    assert "Domanda di valutazione" not in json.dumps(saved)
    # Row i belongs to document i, even though the fake API answered out of order.
    assert vectors.tolist() == [[0.0, 1.0], [1.0, 1.0]]
