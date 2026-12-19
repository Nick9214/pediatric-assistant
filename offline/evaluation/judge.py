"""LLM judge: checks one answer against one written criterion.

The judge is a stronger model than the one that writes the answers, so its verdicts
are more reliable than the model grading itself. It gets the same documents the
answer was written from, so it can tell grounded statements from invented ones.
A sample of its verdicts is reviewed by hand before the numbers are trusted.
"""

from openai import OpenAI
from pydantic import BaseModel

from app.core.prompts import load_prompt
from app.functions.answering.grounded_answer import build_question_message
from app.models import RetrievedDocument

# The text is in `prompts/judge/judge_instructions.txt` (D-043); `{criterion}` marks
# where the text of the criterion goes.
JUDGE_INSTRUCTIONS = load_prompt("judge/judge_instructions.txt")

# The judge model rejects `temperature`; its reasoning effort is fixed here so a change
# of the provider's default cannot change the verdicts silently (D-046). Medium is the
# default every earlier milestone was judged with.
JUDGE_REASONING_EFFORT = "medium"


class JudgeVerdict(BaseModel):
    """The judge's verdict on one criterion.

    Attributes:
        passed: Whether the answer meets the criterion.
        reason: Why, pointing to the part of the answer that decides.
    """

    passed: bool
    reason: str


def judge_answer(
    client: OpenAI,
    judge_model: str,
    criterion: str,
    question: str,
    answer_text: str,
    retrieved_documents: list[RetrievedDocument],
) -> JudgeVerdict:
    """Ask the judge model whether the answer meets the criterion.

    The documents and the question are formatted exactly as the answer model saw
    them; the answer follows in its own tag.

    Args:
        client: The OpenAI client.
        judge_model: The judge model name.
        criterion: The text of the criterion to check.
        question: The parent's question.
        answer_text: The assistant's answer.
        retrieved_documents: The documents the answer was written from.

    Returns:
        The verdict, parsed into `JudgeVerdict` by the SDK (structured output).

    Raises:
        openai.OpenAIError: If the call fails.
    """
    message = (
        build_question_message(question, retrieved_documents)
        + f"\n\n<answer>\n{answer_text}\n</answer>"
    )
    response = client.responses.parse(
        model=judge_model,
        reasoning={"effort": JUDGE_REASONING_EFFORT},
        input=[
            {"role": "system", "content": JUDGE_INSTRUCTIONS.replace("{criterion}", criterion)},
            {"role": "user", "content": message},
        ],
        text_format=JudgeVerdict,
    )
    return response.output_parsed
