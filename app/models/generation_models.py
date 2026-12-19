"""Structured output of the answering model (step 5, D-006, D-007).

These models are internal: the code checks them and builds the API response from
them; they never reach the frontend as they are.
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class Coverage(StrEnum):
    """How far the retrieved documents answer the question, as judged by the model."""

    COVERED = "covered"
    PARTIALLY_COVERED = "partially_covered"
    NOT_COVERED = "not_covered"


class GroundedAnswer(BaseModel):
    """What the answering model returns.

    The descriptions are sent to the model with the schema, so they are part of the
    prompt: change them with the same care as the instructions.

    Attributes:
        answer: The text for the parent.
        coverage: Whether the documents answer the question.
        used_document_ids: The documents the answer takes information from; the
            code checks them and turns them into links (D-006, D-039).
        language: The language of the question, used to pick the fixed texts the
            code adds (D-020, D-038).
    """

    answer: str = Field(description="The answer for the parent, following the rules.")
    coverage: Coverage = Field(
        description=(
            "covered: the documents answer the question. partially_covered: they cover "
            "its topic but not the specific point asked, and the answer still gives some "
            "helpful information from them. not_covered: they do not cover it."
        )
    )
    used_document_ids: list[str] = Field(
        description=(
            "Ids of the documents the answer takes information from, most important "
            "first. Empty if the answer uses no information from the documents; saying "
            "what a document is about is not using it."
        )
    )
    language: str = Field(
        description="Two-letter ISO 639-1 code of the language of the question, e.g. 'it'."
    )
