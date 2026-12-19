"""Tests of the warning-sign rules: situations match, topics and durations do not (D-016, D-045)."""

import pytest

from app.functions.input_checks.warning_sign_rules import find_warning_sign


@pytest.mark.parametrize(
    "question, expected_rule",
    [
        (
            "Mio figlio di 3 mesi ha attacchi di tosse e durante la tosse smette di respirare.",
            "stops_breathing_or_turns_blue",
        ),
        # Age and symptom together: diarrhoea is urgent under 2 months only.
        ("Il mio bimbo di 5 settimane ha la diarrea da ieri.", "diarrhoea_under_2_months"),
        ("Il mio bimbo di 5 mesi ha la diarrea da ieri.", None),
        # A question about a condition, not a child who has it now.
        ("Cos'è la sindrome del bambino scosso?", None),
        # "da 2 settimane" is a duration, not the child's age.
        ("Mia figlia tossisce a raffiche da 2 settimane.", None),
    ],
    ids=["apnoea", "diarrhoea_under_2_months", "diarrhoea_at_5_months", "topic_only", "duration"],
)
def test_find_warning_sign(question: str, expected_rule: str | None) -> None:
    assert find_warning_sign(question) == expected_rule
