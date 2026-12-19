"""Fixed answer shown when a model call fails (D-013, D-030)."""

from app.models import AnswerResponse, Outcome

# Shown to the parent, so it is in Italian (D-012). A failure must never leave an
# urgent case without guidance, so the message repeats where to turn.
UNAVAILABLE_TEXT = (
    "Al momento non riesco a rispondere. Riprova tra qualche minuto. "
    "Se la situazione ti sembra urgente, chiama subito il 112 o contatta il pediatra."
)


def build_unavailable_answer() -> AnswerResponse:
    """Return the fixed answer used when OpenAI cannot be reached or fails.

    Returns:
        An UNAVAILABLE answer with no sources.
    """
    return AnswerResponse(outcome=Outcome.UNAVAILABLE, text=UNAVAILABLE_TEXT)
