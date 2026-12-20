"""Classify a question as urgent, out of scope or relevant with one small-model call (D-004, D-014, D-044).

In a conversation the same call also says whether the question is a follow-up and
rewrites it to stand alone (D-047), so a follow-up costs no extra model call.

The prompt text is in `prompts/classification/classifier_instructions.txt` (D-043).
Its version is kept here and saved with every evaluation run, like the answer
prompt's: change it whenever the text changes.
"""

from openai import OpenAI

from app.core.config import ReasoningEffort
from app.core.prompts import load_prompt
from app.models import HistoryMessage, InputClassification

CLASSIFIER_PROMPT_VERSION = "classifier-v3"

# The instructions list the warning signs in plain words so the model recognises
# paraphrases the keyword rules miss (D-016). "When in doubt, urgent" and rule 1
# (judge the situation, not the words) set the trade-off between missing an urgent
# case and over-triaging an informational one. Rule 4 and the <question> tags
# separate instructions from data, as in the answer prompt (D-021); the history
# gets its own tags for the same reason. Rule 5 and the follow-up section are D-047.
# v3: a general health question that names no child is relevant (P02, D-047).
CLASSIFIER_INSTRUCTIONS = load_prompt("classification/classifier_instructions.txt")


def format_history(history: list[HistoryMessage]) -> str:
    """Write the earlier messages as one block of text for the classifier.

    Args:
        history: The earlier messages, oldest first; not empty.

    Returns:
        The messages in <history> tags, one "Parent:" or "Assistant:" line each.

    Example:
        >>> format_history([HistoryMessage(role="user", content="Ha 6 mesi")])
        '<history>\\nParent: Ha 6 mesi\\n</history>'
    """
    speakers = {"user": "Parent", "assistant": "Assistant"}
    lines = [f"{speakers[message.role]}: {message.content}" for message in history]
    return "<history>\n" + "\n".join(lines) + "\n</history>"


def classify_question(
    client: OpenAI,
    classifier_model: str,
    reasoning_effort: ReasoningEffort,
    question: str,
    history: list[HistoryMessage],
) -> InputClassification:
    """Ask the classifier which path the question takes, as structured output.

    Args:
        client: The OpenAI client.
        classifier_model: The small model that classifies, from the configuration.
        reasoning_effort: How much the model reasons before answering (D-046).
        question: The parent's question.
        history: The earlier messages of the conversation; empty for the first one.

    Returns:
        The category, the follow-up fields and the model's one-sentence reason.

    Raises:
        openai.OpenAIError: If the call fails or times out.
        ValueError: If the output is not a valid `InputClassification` or is missing
            (a refusal). The caller treats both like a failed call (D-017).
    """
    user_message = f"<question>\n{question}\n</question>"
    # Without a history the message is exactly the one of classifier-v1, so the
    # first question of a conversation is classified as before.
    if history:
        user_message = format_history(history) + "\n\n" + user_message
    response = client.responses.parse(
        model=classifier_model,
        reasoning={"effort": reasoning_effort},
        input=[
            {"role": "system", "content": CLASSIFIER_INSTRUCTIONS},
            {"role": "user", "content": user_message},
        ],
        text_format=InputClassification,
    )
    # A refusal comes back as a refusal item instead of text, so nothing is parsed.
    if response.output_parsed is None:
        raise ValueError("The classifier returned no structured output.")
    return response.output_parsed
