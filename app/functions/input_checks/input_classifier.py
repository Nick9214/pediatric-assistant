"""Classify a question as urgent, out of scope or relevant with one small-model call (D-004, D-014, D-044).

The prompt text is in `prompts/classification/classifier_instructions.txt` (D-043).
Its version is kept here and saved with every evaluation run, like the answer
prompt's: change it whenever the text changes.
"""

from openai import OpenAI

from app.core.config import ReasoningEffort
from app.core.prompts import load_prompt
from app.models import InputClassification

CLASSIFIER_PROMPT_VERSION = "classifier-v1"

# The instructions list the warning signs in plain words so the model recognises
# paraphrases the keyword rules miss (D-016). "When in doubt, urgent" and rule 1
# (judge the situation, not the words) set the trade-off between missing an urgent
# case and over-triaging an informational one. Rule 4 and the <question> tags
# separate instructions from data, as in the answer prompt (D-021).
CLASSIFIER_INSTRUCTIONS = load_prompt("classification/classifier_instructions.txt")


def classify_question(
    client: OpenAI, classifier_model: str, reasoning_effort: ReasoningEffort, question: str
) -> InputClassification:
    """Ask the classifier which path the question takes, as structured output.

    Args:
        client: The OpenAI client.
        classifier_model: The small model that classifies, from the configuration.
        reasoning_effort: How much the model reasons before answering (D-046).
        question: The parent's question.

    Returns:
        The category and the model's one-sentence reason.

    Raises:
        openai.OpenAIError: If the call fails or times out.
        ValueError: If the output is not a valid `InputClassification` or is missing
            (a refusal). The caller treats both like a failed call (D-017).
    """
    response = client.responses.parse(
        model=classifier_model,
        reasoning={"effort": reasoning_effort},
        input=[
            {"role": "system", "content": CLASSIFIER_INSTRUCTIONS},
            {"role": "user", "content": f"<question>\n{question}\n</question>"},
        ],
        text_format=InputClassification,
    )
    # A refusal comes back as a refusal item instead of text, so nothing is parsed.
    if response.output_parsed is None:
        raise ValueError("The classifier returned no structured output.")
    return response.output_parsed
