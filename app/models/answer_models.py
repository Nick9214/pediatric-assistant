"""Request and response models of the answers API (the contract with the frontend)."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Outcome(StrEnum):
    """What kind of answer the assistant gives; the frontend uses it to style the message.

    Each value maps to one path of the workflow:
    - ANSWERED: an answer grounded in the sources, with citations.
    - NOT_COVERED: the sources don't cover the question, so the assistant abstains (D-007).
    - URGENT: fixed referral to 112 or the pediatrician, before any retrieval (D-005).
    - OUT_OF_SCOPE: fixed polite refusal (D-014).
    - UNAVAILABLE: fixed safe message when a model call fails (D-017). It is an expected
      answer, not a server error, so it is returned with HTTP 200.
    """

    ANSWERED = "answered"
    NOT_COVERED = "not_covered"
    URGENT = "urgent"
    OUT_OF_SCOPE = "out_of_scope"
    UNAVAILABLE = "unavailable"


class AnswerRequest(BaseModel):
    """A parent's question.

    Attributes:
        question: The question text. Surrounding whitespace is removed, so a blank
            question is rejected. The upper bound keeps prompts and costs predictable.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=1000)


class Source(BaseModel):
    """A source document cited by an answer.

    Attributes:
        title: Title of the document.
        publisher: The scientific society that published it.
        url: Link to the original document.
    """

    title: str
    publisher: Literal["SIP", "SIN"]
    url: str


class AnswerResponse(BaseModel):
    """The assistant's reply to a question.

    Attributes:
        outcome: Which path of the workflow produced the reply.
        text: The text shown to the parent, disclaimer included (D-020).
        sources: The cited documents; empty when nothing is cited.
    """

    outcome: Outcome
    text: str
    sources: list[Source] = Field(default_factory=list)
