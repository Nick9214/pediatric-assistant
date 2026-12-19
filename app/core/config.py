"""Load the non-secret configuration of the assistant service.

Non-secret settings live in a TOML file (`config.toml`, created from the versioned
`config.example.toml`). Secrets such as `OPENAI_API_KEY` never live here: they come
only from environment variables (see `.env.example`).
"""

import os
import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

# Reasoning effort accepted by the GPT-6.x models. They reject `temperature` (HTTP
# 400): effort is the only generation setting, so it is set explicitly (D-046).
ReasoningEffort = Literal["low", "medium", "high", "xhigh", "max"]

# Environment variable that points to the TOML file; tests use it to load the example file.
CONFIG_PATH_ENV_VAR = "ASSISTANT_CONFIG_PATH"
DEFAULT_CONFIG_PATH = Path("config.toml")


class AssistantSettings(BaseModel):
    """Non-secret settings of the assistant service and its commands.

    Attributes:
        log_level: Minimum level of the log messages written by the service.
        embedding_model: OpenAI embedding model used for documents and questions
            (D-031). Changing it requires rebuilding the index.
        answer_model: OpenAI model that writes the answers (D-034).
        answer_reasoning_effort: Reasoning effort of the answer model (D-046).
        classifier_model: OpenAI model that classifies the questions (D-004, D-044).
        classifier_reasoning_effort: Reasoning effort of the classifier (D-046).
        index_dir: Directory of the index files, written by the `build_index`
            command and loaded by the service at startup.
        retrieval_top_k: How many documents are retrieved for each question.
    """

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    embedding_model: str
    answer_model: str
    # The defaults are the values written in config.example.toml.
    answer_reasoning_effort: ReasoningEffort = "medium"
    classifier_model: str
    classifier_reasoning_effort: ReasoningEffort = "low"
    index_dir: Path = Path("data/index")
    retrieval_top_k: int = Field(default=3, ge=1)


def load_assistant_settings() -> AssistantSettings:
    """Read the TOML configuration file and validate it.

    The file path is taken from `ASSISTANT_CONFIG_PATH`, or defaults to
    `config.toml` in the current directory.

    Returns:
        The validated settings.

    Raises:
        FileNotFoundError: If the configuration file does not exist. The message says
            how to create it, because this is the most likely first-run mistake.
        pydantic.ValidationError: If a setting has an invalid value.
    """
    config_path = Path(os.environ.get(CONFIG_PATH_ENV_VAR, DEFAULT_CONFIG_PATH))
    if not config_path.is_file():
        raise FileNotFoundError(
            f"Configuration file '{config_path}' not found. "
            "Copy 'config.example.toml' to 'config.toml' and adjust it."
        )
    with config_path.open("rb") as config_file:
        return AssistantSettings.model_validate(tomllib.load(config_file))
