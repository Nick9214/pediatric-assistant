"""Structured output of the input classifier (D-004, D-014, D-044, D-047).

Internal model: the code reads `category` to route the question and, in a
conversation, `is_follow_up` and `standalone_question` to choose the search query
(D-047); it never reaches the frontend as it is.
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

    The fields are filled in order, so the model first decides whether the question
    continues the conversation and rewrites it, and only then picks the category:
    "and if he also has a fever?" is judged as the standalone question, with the
    child's age from the history (D-047).

    Attributes:
        reason: One sentence explaining the category.
        is_follow_up: Whether the question needs the earlier messages to be
            understood. Read by the code only when there is a history.
        standalone_question: The question rewritten so it can be understood without
            the history, or None when it is not a follow-up. Read by the code only
            when there is a history and `is_follow_up` is true.
        category: Urgent, out of scope or relevant; routes the question.
    """

    reason: str = Field(description="One short sentence, in English, explaining the category.")
    # No defaults: with structured outputs every field is required, and the model
    # must say explicitly whether the question is a follow-up.
    is_follow_up: bool = Field(
        description=(
            "true only if the question cannot be understood without the earlier "
            "messages. Always false when there are no earlier messages."
        )
    )
    standalone_question: str | None = Field(
        description=(
            "When is_follow_up is true: the question rewritten so it can be understood "
            "alone, in the language of the question. Otherwise null."
        )
    )
    category: InputCategory = Field(
        description=(
            "urgent: describes a child who may need emergency care now. out_of_scope: "
            "not about children's health and care. relevant: any other question."
        )
    )
