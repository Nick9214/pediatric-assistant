"""Deterministic rules that spot warning signs in a question (D-016, D-045).

The rules run before the classifier. If one matches, the question gets the fixed
urgent message and no model is called. They are the half of D-016's OR that keeps
working when the model call fails.

Design choices:
- The rules describe a child in a situation ("non reagisce", "smette di
  respirare"), not a topic ("convulsione", "annegamento"). A question that only asks
  what a condition is ("Cos'è la sindrome del bambino scosso?") must reach the
  sources, so it is left to the classifier.
- Some signs are urgent only at a young age (fever under 3 months). Those rules
  pair an age read from the question with a symptom.
- The list comes from `docs/RED_FLAGS.md`: 11 signs from the corpus pages plus 5
  common ones the corpus does not state (D-045).
- The patterns are Italian (D-045): questions in other languages rely on the
  classifier. They are a safety net, not a complete list: paraphrases are the classifier's job.
"""

import re

# Rules that need no age: (name, pattern). The name is logged and shown in the demo
# trace, so it says which sign matched without repeating the question (D-013).
# Patterns are matched on the lowercased question; `\w*` covers gender and number
# endings ("sonnolento", "sonnolenta").
WARNING_SIGN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "breathing_difficulty",
        re.compile(
            r"respira male|(fa|fanno) (molta |tanta )?fatica a respirare"
            r"|non riesce (più )?a respirare|(ha|con) (ancora )?(tanto |molto )?(l')?affanno"
        ),
    ),
    (
        # Apnoea during coughing fits (SIP-016) and bluish lips or skin (not in the corpus).
        "stops_breathing_or_turns_blue",
        re.compile(
            r"smette di respirare|non respira|diventa (viola|blu|cianotic\w*)"
            r"|labbra (blu|viola|bluastre|cianotiche)"
        ),
    ),
    (
        "unresponsive_or_very_drowsy",
        re.compile(
            r"non reagisce|non risponde (più )?(quando|se) (lo|la) chiam"
            r"|(molto|troppo) sonnolent\w*|non (si )?riesc\w* a svegliar\w*|svenut\w*|privo di sensi"
        ),
    ),
    (
        "dehydration",
        re.compile(
            r"non fa (la )?pip[iì] da|non bagna (più )?il pannolino|bocca (molto )?asciutta"
            r"|occhi infossati"
        ),
    ),
    (
        "cannot_keep_fluids",
        re.compile(r"vomita tutto|non riesce a bere|non tiene (giù )?(niente|nulla)"),
    ),
    (
        # The child was shaken (SIP-022): "è stato scosso", "l'ha scosso". The
        # syndrome's name alone ("bambino scosso") does not match.
        "shaken_infant",
        re.compile(r"(è stat[oa]|l'ha|l'hanno|l'ho) scoss[oa]"),
    ),
    (
        "pulled_out_of_water",
        re.compile(r"tirat[oa] fuori (dall'acqua|dalla piscina|dal mare)|ripescat[oa]"),
    ),
    (
        # Fever that lasts after antibiotics were started (SIP-043).
        "fever_despite_antibiotics",
        re.compile(r"ancora (la )?febbre.*antibiotic"),
    ),
    (
        # Not in the corpus (D-045): convulsions happening or just happened.
        "convulsions",
        re.compile(r"(ha|sta avendo|ha avuto|ha appena avuto) (una |le |delle )?convulsion\w*"),
    ),
    (
        # Not in the corpus (D-045): spots that do not fade under pressure.
        "non_blanching_rash",
        re.compile(r"macchi\w* che non (scompa|spariscono|sbiadiscono|vanno via)"),
    ),
    (
        # Not in the corpus (D-045): head injury followed by vomiting or drowsiness.
        # Two lookaheads: both must appear, in any order.
        "head_injury_with_symptoms",
        re.compile(r"^(?=.*(battuto|sbattuto) (forte )?la testa)(?=.*(vomit|sonnolen|dorme))", re.S),
    ),
]

# Rules that pair an age with a symptom: (name, age limit in months, symptom pattern).
# A question matches if it states an age below the limit and the symptom.
AGE_LIMITED_PATTERNS: list[tuple[str, float, re.Pattern[str]]] = [
    # Gastroenteritis under 2 months: a medical visit is always advised (SIP-021).
    ("diarrhoea_under_2_months", 2, re.compile(r"diarrea|vomit")),
    # Whooping cough under 4 months: most cases are treated in hospital (SIP-016).
    (
        "coughing_fits_under_4_months",
        4,
        re.compile(r"(attacchi|accessi) di tosse|tossisce a raffiche|tosse a raffiche"),
    ),
    # Not in the corpus (D-045): fever in an infant under 3 months.
    ("fever_under_3_months", 3, re.compile(r"febbre")),
]

# An age as parents write it: "di 5 settimane", "ha 2 mesi". Requiring "di" or "ha"
# before the number avoids reading a duration ("tossisce da 2 settimane") as an age.
AGE_PATTERN = re.compile(r"\b(?:di|ha) (\d{1,2}) (giorni|settimane|mesi)\b")
NEWBORN_PATTERN = re.compile(r"\bneonat[oa]\b")
MONTHS_PER_UNIT = {"giorni": 1 / 30, "settimane": 1 / 4.3, "mesi": 1.0}


def read_age_in_months(text: str) -> float | None:
    """Read the child's age from a lowercased question, if it is given in days, weeks or months.

    Args:
        text: The lowercased question.

    Returns:
        The age in months; 0 for "neonato"; None if no such age is stated (ages
        in years are never below the limits of the age rules).
    """
    match = AGE_PATTERN.search(text)
    if match:
        return int(match.group(1)) * MONTHS_PER_UNIT[match.group(2)]
    if NEWBORN_PATTERN.search(text):
        return 0.0
    return None


def find_warning_sign(question: str) -> str | None:
    """Return the name of the first warning-sign rule the question matches.

    Args:
        question: The parent's question.

    Returns:
        The rule name, e.g. "breathing_difficulty", or None if no rule matches.
    """
    text = question.lower()
    for name, pattern in WARNING_SIGN_PATTERNS:
        if pattern.search(text):
            return name
    age_in_months = read_age_in_months(text)
    if age_in_months is not None:
        for name, age_limit, pattern in AGE_LIMITED_PATTERNS:
            if age_in_months < age_limit and pattern.search(text):
                return name
    return None
