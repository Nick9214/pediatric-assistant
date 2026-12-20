"""Request and response models of the answers API (the contract with the frontend)."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Limits of the conversation history (D-047). One exchange is enough to resolve
# "and at 8 months?" or "and if he also vomits?"; five keep the topic of a longer
# conversation in view for a few hundred tokens more per classifier call. The
# assistant's limit is higher because its answers are longer than the questions.
MAX_HISTORY_MESSAGES = 10
MAX_USER_MESSAGE_CHARS = 1000
MAX_ASSISTANT_MESSAGE_CHARS = 4000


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


class HistoryMessage(BaseModel):
    """One earlier message of the conversation, sent back by the frontend (D-047).

    The service keeps no state: the frontend sends the last exchanges with every
    question. The history is used only by the classifier, to tell a follow-up
    question and to rewrite it as a question that stands alone; it never reaches
    the answer model.

    Attributes:
        role: Who wrote the message: the parent ("user") or the assistant.
        content: The text. For the assistant, the answer without the disclaimer.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_length(self) -> "HistoryMessage":
        """Reject messages longer than the limit of their role."""
        limit = MAX_USER_MESSAGE_CHARS if self.role == "user" else MAX_ASSISTANT_MESSAGE_CHARS
        if len(self.content) > limit:
            raise ValueError(f"A {self.role} message can have at most {limit} characters.")
        return self


class AnswerRequest(BaseModel):
    """A parent's question, with the earlier messages of the conversation.

    Attributes:
        question: The question text. Surrounding whitespace is removed, so a blank
            question is rejected. The upper bound keeps prompts and costs predictable.
        history: The last exchanges before this question, oldest first; empty for
            the first message. Pairs of user then assistant messages, at most
            `MAX_HISTORY_MESSAGES`. A history outside these limits is rejected
            (HTTP 422), not cut: trimming it is the frontend's job (D-047).
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=MAX_USER_MESSAGE_CHARS)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=MAX_HISTORY_MESSAGES)

    @model_validator(mode="after")
    def check_history_order(self) -> "AnswerRequest":
        """Check that the history is complete exchanges: user, assistant, user, ...

        The current question is the next user message, so the history must end with
        the assistant's answer.
        """
        for position, message in enumerate(self.history):
            expected_role = "user" if position % 2 == 0 else "assistant"
            if message.role != expected_role:
                raise ValueError(
                    "The history must alternate user and assistant messages, starting with user."
                )
        if len(self.history) % 2 != 0:
            raise ValueError("The history must end with an assistant message.")
        return self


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
