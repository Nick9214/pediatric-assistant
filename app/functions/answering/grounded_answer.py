"""Write a structured answer from the retrieved documents with one model call (D-041)."""

from html import escape

from openai import OpenAI

from app.core.config import ReasoningEffort
from app.functions.answering.answer_prompt import ANSWER_INSTRUCTIONS
from app.models import GroundedAnswer, RetrievedDocument


def build_question_message(question: str, retrieved_documents: list[RetrievedDocument]) -> str:
    """Put the retrieved documents and the question in one message for the model.

    Each document is wrapped in a tag carrying its id, title, publisher and year.
    The model cites documents by this id (D-006). The format is the one the baseline
    used, so the evaluation compares only the added structure and checks.
    The LLM judge of the evaluation reuses it, to see what the model saw.

    Args:
        question: The parent's question.
        retrieved_documents: The documents found for the question, best first.

    Returns:
        The text of the user message.
    """
    document_blocks = []
    for item in retrieved_documents:
        document = item.document
        # Escape attribute values: a quote in a title would break the tag.
        document_blocks.append(
            f'<document id="{escape(document.id)}" title="{escape(document.title)}" '
            f'publisher="{document.publisher}" year="{document.year}">\n'
            f"{document.text}\n"
            "</document>"
        )
    documents = "\n".join(document_blocks)
    return f"<documents>\n{documents}\n</documents>\n\n<question>\n{question}\n</question>"


def generate_grounded_answer(
    client: OpenAI,
    answer_model: str,
    reasoning_effort: ReasoningEffort,
    question: str,
    retrieved_documents: list[RetrievedDocument],
) -> GroundedAnswer:
    """Ask the model to answer the question from the documents, as structured output.

    One call to the Responses API. The SDK parses the output into `GroundedAnswer`,
    so the code receives typed fields (coverage, cited ids, language) instead of
    parsing text. Nothing here trusts those fields: the caller checks the cited ids
    against the retrieved documents (D-006).

    Args:
        client: The OpenAI client.
        answer_model: The model that writes the answer, from the configuration.
        reasoning_effort: How much the model reasons before answering (D-046).
        question: The parent's question.
        retrieved_documents: The documents found for the question.

    Returns:
        The model's answer, coverage, cited document ids and question language.

    Raises:
        openai.OpenAIError: If the call fails or times out.
        ValueError: If the output is not a valid `GroundedAnswer` (the SDK raises
            `pydantic.ValidationError`, a ValueError) or is missing, e.g. because
            the model refused to answer.
    """
    # parse() sends the GroundedAnswer schema (through the `text_format` parameter) to the model and uses 
    # Pydantic to validate the response and build a GroundedAnswer instance.
    response = client.responses.parse(
        model=answer_model,
        reasoning={"effort": reasoning_effort},
        input=[
            {"role": "system", "content": ANSWER_INSTRUCTIONS},
            {"role": "user", "content": build_question_message(question, retrieved_documents)},
        ],
        text_format=GroundedAnswer,
    )
    # A refusal comes back as a refusal item instead of text, so nothing is parsed.
    if response.output_parsed is None:
        raise ValueError("The model returned no structured answer.")
    return response.output_parsed
