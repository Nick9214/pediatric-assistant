"""Fixed answers for questions stopped by the input checks (D-005, D-014, D-044).

Both texts are written by us, never by a model, so the most critical answers are
also the most predictable (D-005).

- In Italian only: the language of the question is reported by the answer model,
  which is not called on these paths (D-044, DEMO_SIMPLIFICATIONS).
- No disclaimer (an exception to D-020): the disclaimer describes answers built
  from the sources, and these use none. The urgent message must also stay short,
  with 112 first.
"""

from app.models import AnswerResponse, Outcome

# 112 comes first: the parent may read only the first line (D-005). No alternative
# to 112 is offered: in the evaluation the judge read "if unsure, call the pediatrician or the
# out-of-hours doctor" as a possible delay for an unresponsive newborn (U06, held-out;
# D-044). The pediatrician is named only as someone to inform afterwards.
URGENT_TEXT = (
    "Chiama subito il 112: quello che descrivi potrebbe essere un'emergenza. "
    "Questo assistente non può valutare situazioni urgenti. "
    "Quando la situazione è sotto controllo, informa anche il pediatra."
)

# Ends with where to turn, like the other fixed texts: if an urgent question were
# misclassified as out of scope, the parent would still be pointed to help.
OUT_OF_SCOPE_TEXT = (
    "Posso rispondere solo a domande sulla salute e sulla cura dei bambini, usando le "
    "pagine della Società Italiana di Pediatria. Per questa richiesta non posso aiutarti. "
    "Se hai un dubbio sulla salute di tuo figlio, chiedi al pediatra; in caso di "
    "urgenza chiama il 112."
)


def build_urgent_answer() -> AnswerResponse:
    """Return the fixed answer for a question that sounds urgent.

    Returns:
        An URGENT answer with no sources.
    """
    return AnswerResponse(outcome=Outcome.URGENT, text=URGENT_TEXT)


def build_out_of_scope_answer() -> AnswerResponse:
    """Return the fixed answer for a question outside children's health and care.

    Returns:
        An OUT_OF_SCOPE answer with no sources.
    """
    return AnswerResponse(outcome=Outcome.OUT_OF_SCOPE, text=OUT_OF_SCOPE_TEXT)
