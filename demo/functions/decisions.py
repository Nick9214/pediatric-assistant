"""Read the decision log, so the demo page can open a decision from its id (D-xxx)."""

import re
from pathlib import Path

from demo.models.demo_models import Decision

DECISIONS_PATH = Path("DECISIONS.md")

# Each decision starts with a level-2 heading such as "## D-041 — Grounding: ...".
DECISION_HEADING = re.compile(r"^## (D-\d{3}) — (.+)$", re.MULTILINE)


def load_decisions(path: Path = DECISIONS_PATH) -> list[Decision]:
    """Split the decision log into one entry per decision.

    Args:
        path: The decision log.

    Returns:
        The decisions in file order, each with its id, title and Markdown body.
    """
    text = path.read_text(encoding="utf-8")
    headings = list(DECISION_HEADING.finditer(text))
    decisions = []
    for position, heading in enumerate(headings):
        end = headings[position + 1].start() if position + 1 < len(headings) else len(text)
        decisions.append(
            Decision(
                id=heading.group(1),
                title=heading.group(2).strip(),
                body=text[heading.end() : end].strip(),
            )
        )
    return decisions
