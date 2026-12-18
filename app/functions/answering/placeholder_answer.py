"""Temporary fixed answer used by the walking skeleton (step 0).

It lets a request go through every layer (route -> task -> function) before any
retrieval or model call exists. It is deleted when the naive RAG baseline (step 3)
replaces it.
"""

from app.models import AnswerResponse, Outcome

# Shown to the user, so it is in Italian (D-012). NOT_COVERED is the honest outcome:
# the placeholder has no sources, so it covers nothing and cites nothing.
PLACEHOLDER_TEXT = (
    "Risposta di prova: l'assistente non è ancora collegato alle fonti SIN e SIP."
)


def build_placeholder_answer() -> AnswerResponse:
    """Return the fixed placeholder answer.

    Returns:
        A NOT_COVERED answer with no sources.
    """
    return AnswerResponse(outcome=Outcome.NOT_COVERED, text=PLACEHOLDER_TEXT)
