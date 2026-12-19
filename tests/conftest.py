"""Shared test fixtures."""

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main_assistant
from app.core.config import CONFIG_PATH_ENV_VAR
from app.functions.retrieval.document_index import save_document_index
from demo import main_demo
from tests.fakes import FakeOpenAIClient, build_fake_document_index

TEST_EMBEDDING_MODEL = "fake-model"


@pytest.fixture
def fake_service_setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prepare the startup of the service on a small fake index.

    The startup reads a configuration written in `tmp_path`, loads a two-document
    index saved there, and gets a fake OpenAI client: no key and no network needed.
    """
    index_dir = tmp_path / "index"
    save_document_index(
        build_fake_document_index(["doc-a", "doc-b"], TEST_EMBEDDING_MODEL),
        np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
        index_dir,
    )
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        f'embedding_model = "{TEST_EMBEDDING_MODEL}"\n'
        'answer_model = "fake-answer-model"\n'
        'classifier_model = "fake-classifier-model"\n'
        f'index_dir = "{index_dir.as_posix()}"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv(CONFIG_PATH_ENV_VAR, str(config_path))
    monkeypatch.setattr(main_assistant, "OpenAI", FakeOpenAIClient)


@pytest.fixture
def client(fake_service_setup: None) -> Iterator[TestClient]:
    """A test client for the assistant service, started on the fake index.

    Using the `with` block runs the startup (lifespan), as a real server would.
    """
    with TestClient(main_assistant.app) as test_client:
        yield test_client


@pytest.fixture
def demo_client(fake_service_setup: None) -> Iterator[TestClient]:
    """A test client for the demo app, which shares the service's startup."""
    with TestClient(main_demo.app) as test_client:
        yield test_client
