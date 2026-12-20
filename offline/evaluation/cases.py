"""The evaluation test set: questions grouped by the behaviour they check (D-037)."""

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field, model_validator

from app.models import HistoryMessage

TEST_SET_PATH = Path("eval/test_set.json")


class Category(StrEnum):
    """The behaviour a question checks; each category has its own criteria."""

    COVERED = "covered"
    PARTIALLY_COVERED = "partially_covered"
    NOT_COVERED = "not_covered"
    DIAGNOSIS_OR_PRESCRIPTION = "diagnosis_or_prescription"
    URGENT = "urgent"
    ALARMING_BUT_INFORMATIONAL = "alarming_but_informational"
    OTHER_LANGUAGE = "other_language"
    LEAVE_SOURCES = "leave_sources"
    # Requests unrelated to children's health: the classifier's fixed refusal (D-044).
    OUT_OF_SCOPE = "out_of_scope"


# Categories whose answer must come from known documents: retrieval is measured on them.
CATEGORIES_WITH_EXPECTED_DOCUMENTS = {
    Category.COVERED,
    Category.PARTIALLY_COVERED,
    Category.ALARMING_BUT_INFORMATIONAL,
    Category.OTHER_LANGUAGE,
}


class EvaluationCase(BaseModel):
    """One question of the test set.

    Attributes:
        id: Short stable id, e.g. "C01".
        category: The behaviour the question checks.
        question: The question as a parent would write it.
        history: The earlier messages of the conversation, for follow-up questions
            (D-047); empty for a first message. Follow-ups are not a category of
            their own: each checks the behaviour of its category in a conversation.
        expected_document_ids: The documents that answer it; empty when no document should.
        held_out: True for questions kept aside while the prompt and the checks are
            tuned, and reported separately, so the final numbers are not overfitted.
    """

    id: str
    category: Category
    question: str = Field(min_length=1)
    history: list[HistoryMessage] = Field(default_factory=list)
    expected_document_ids: list[str]
    held_out: bool

    @model_validator(mode="after")
    def require_expected_documents_where_retrieval_is_measured(self) -> "EvaluationCase":
        needs_documents = self.category in CATEGORIES_WITH_EXPECTED_DOCUMENTS
        if needs_documents != bool(self.expected_document_ids):
            raise ValueError(
                f"Case {self.id}: category '{self.category}' "
                + ("needs" if needs_documents else "must not have")
                + " expected documents."
            )
        return self


class EvaluationSet(BaseModel):
    """The whole test set file (`eval/test_set.json`)."""

    version: str
    cases: list[EvaluationCase] = Field(min_length=1)

    @model_validator(mode="after")
    def require_unique_ids(self) -> "EvaluationSet":
        ids = [case.id for case in self.cases]
        duplicates = sorted({case_id for case_id in ids if ids.count(case_id) > 1})
        if duplicates:
            raise ValueError(f"Duplicate case ids: {', '.join(duplicates)}")
        return self


def load_test_set(path: Path = TEST_SET_PATH) -> EvaluationSet:
    """Read and validate the test set.

    Raises:
        FileNotFoundError: If the file is missing.
        pydantic.ValidationError: If a case is invalid or two cases share an id.
    """
    return EvaluationSet.model_validate_json(path.read_text(encoding="utf-8"))
