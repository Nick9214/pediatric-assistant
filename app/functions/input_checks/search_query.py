"""Choose the question that retrieval and the answer model work on (D-047)."""

from app.models import HistoryMessage, InputClassification


def select_search_query(
    question: str, history: list[HistoryMessage], classification: InputClassification
) -> str:
    """Return the standalone question for a follow-up, otherwise the parent's question.

    The decision is taken here, in code, and not left to the model: the first
    message of a conversation is never rewritten, even if the classifier wrongly
    says it is a follow-up, and a follow-up without a rewrite falls back to the
    parent's own words.

    Args:
        question: The parent's question, as written.
        history: The earlier messages; empty for the first message.
        classification: The classifier's output for this question.

    Returns:
        The text to embed for retrieval and to send to the answer model.

    Example:
        >>> classification = InputClassification(
        ...     reason="Follow-up.", is_follow_up=True,
        ...     standalone_question="Quando si introduce l'uovo a 8 mesi?", category="relevant",
        ... )
        >>> select_search_query("E a 8 mesi?", [], classification)
        'E a 8 mesi?'
    """
    if history and classification.is_follow_up and classification.standalone_question:
        return classification.standalone_question
    return question
