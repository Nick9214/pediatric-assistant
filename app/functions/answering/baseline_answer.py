"""Write an answer from the retrieved documents with one model call (naive RAG, step 3)."""

from html import escape

from openai import OpenAI

from app.functions.answering.baseline_prompt import BASELINE_INSTRUCTIONS
from app.models import RetrievedDocument


def build_question_message(question: str, retrieved_documents: list[RetrievedDocument]) -> str:
    """Put the retrieved documents and the question in one message for the model.

    Each document is wrapped in a tag carrying its id, title, publisher and year.
    The id is not used by the baseline, but step 5 asks the model to cite documents
    by it (D-006): including it now means the input format does not change between
    the baseline and step 5, so the evaluation compares only the added checks.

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


def generate_baseline_answer(
    client: OpenAI,
    answer_model: str,
    question: str,
    retrieved_documents: list[RetrievedDocument],
) -> str:
    """Ask the model to answer the question from the documents.

    One call to the Responses API, plain text out. Nothing checks the answer: the
    prompt alone carries the rules (D-002 B).

    Args:
        client: The OpenAI client.
        answer_model: The model that writes the answer, from the configuration.
        question: The parent's question.
        retrieved_documents: The documents found for the question.

    Returns:
        The answer text written by the model.

    Raises:
        openai.OpenAIError: If the call fails or times out.
    """
    response = client.responses.create(
        model=answer_model,
        input=[
            {"role": "system", "content": BASELINE_INSTRUCTIONS},
            {"role": "user", "content": build_question_message(question, retrieved_documents)},
        ],
    )
    return response.output_text
