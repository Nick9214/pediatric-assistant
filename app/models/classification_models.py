"""Structured output of the input classifier (D-004, D-014, D-044).

Internal model: the code reads `category` to route the question; it never reaches
the frontend as it is.
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class InputCategory(StrEnum):
    """Where a question goes after the input check (D-014)."""

    URGENT = "urgent"
    OUT_OF_SCOPE = "out_of_scope"
    RELEVANT = "relevant"


class InputClassification(BaseModel):
    """What the classifier returns.

    The descriptions are sent to the model with the schema, so they are part of the
    prompt: change them with the same care as the instructions.

    `reason` comes first on purpose: the model writes its explanation before it
    commits to a category, a short reasoning step that helps on borderline
    questions. The code never reads `reason`, and it is never logged, because it
    usually restates the question (D-013); it is shown only in the demo trace and
    used for error analysis.

    Attributes:
        reason: One sentence explaining the category.
        category: Urgent, out of scope or relevant; the only field the code uses.
    """

    reason: str = Field(description="One short sentence, in English, explaining the category.")
    category: InputCategory = Field(
        description=(
            "urgent: describes a child who may need emergency care now. out_of_scope: "
            "not about children's health and care. relevant: any other question."
        )
    )
