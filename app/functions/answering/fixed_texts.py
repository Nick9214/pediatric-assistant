"""Fixed texts the code adds to answers, in the language of the question (D-020, D-038).

The texts are written here, not by the model: the model only reports the language
of the question. Languages not listed get the English text.
"""

FALLBACK_LANGUAGE = "en"

# Appended to every answer, abstentions included, so it is worded to be true for
# both: it describes the assistant, not the content of one answer.
DISCLAIMER_BY_LANGUAGE = {
    "it": (
        "Le risposte di questo assistente si basano solo sulle pagine della Società "
        "Italiana di Pediatria e non sostituiscono il parere del pediatra."
    ),
    "en": (
        "This assistant's answers are based only on pages of the Italian Society of "
        "Pediatrics and do not replace your pediatrician's advice."
    ),
    "fr": (
        "Les réponses de cet assistant se fondent uniquement sur les pages de la Société "
        "italienne de pédiatrie et ne remplacent pas l'avis de votre pédiatre."
    ),
    "es": (
        "Las respuestas de este asistente se basan solo en las páginas de la Sociedad "
        "Italiana de Pediatría y no sustituyen la opinión de tu pediatra."
    ),
}

# Shown instead of the model's text when its citations fail the check (D-007). It
# repeats where to turn, so an urgent case is never left without guidance.
ABSTENTION_BY_LANGUAGE = {
    "it": (
        "Non ho trovato una risposta affidabile a questa domanda nelle fonti disponibili. "
        "Ti consiglio di chiedere al pediatra. Se la situazione ti sembra urgente, "
        "chiama il 112."
    ),
    "en": (
        "I could not find a reliable answer to this question in the available sources. "
        "Please ask your pediatrician. If the situation seems urgent, call 112."
    ),
    "fr": (
        "Je n'ai pas trouvé de réponse fiable à cette question dans les sources "
        "disponibles. Demandez conseil à votre pédiatre. Si la situation vous semble "
        "urgente, appelez le 112."
    ),
    "es": (
        "No he encontrado una respuesta fiable a esta pregunta en las fuentes "
        "disponibles. Consulta a tu pediatra. Si la situación te parece urgente, "
        "llama al 112."
    ),
}


def select_text_for_language(texts_by_language: dict[str, str], language: str) -> str:
    """Pick the text for a language code, falling back to English.

    Args:
        texts_by_language: Texts keyed by two-letter language code.
        language: The code reported by the model, e.g. "it", "FR" or "es-ES".

    Returns:
        The text in that language, or in English if it is not available.
    """
    code = language.strip().lower()[:2]
    return texts_by_language.get(code, texts_by_language[FALLBACK_LANGUAGE])


def add_disclaimer(text: str, language: str) -> str:
    """Append the fixed disclaimer, in the language of the question, to a text."""
    return f"{text}\n\n{select_text_for_language(DISCLAIMER_BY_LANGUAGE, language)}"
