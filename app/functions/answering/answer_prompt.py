"""Prompt of the answering model (step 5: structured output, D-006, D-007).

Rules 1-8 are those of the baseline (`baseline-v1`, step 3), so the evaluation
compares the added structure and checks, not new rules. What changes: rule 2 also
covers questions the documents answer only in part, or only for a different
situation (added in grounded-v2); rule 9 keeps ids and links out of the text; and
the output fields are explained. grounded-v3 states that saying what a document is
about is not using it, so such an answer is not covered and cites nothing (D-039).

The text is in `prompts/answering/answer_instructions.txt` (D-043); the version is
kept here, next to the code that loads it, and is saved with every evaluation run,
so results can be compared before and after a change (CLAUDE.md §3). Change the
version whenever the text changes.
"""

from app.core.prompts import load_prompt

ANSWER_PROMPT_VERSION = "grounded-v3"

# Rule 5 is deliberately generic: the list of red flags comes from the sources and
# is enforced by code in step 6 (D-016), not written from general knowledge here.
# Rule 8 and the tags built by `build_question_message` separate instructions from
# data, a minimal defence against instructions hidden in the text (D-021).
# The citation rule ("only documents the answer uses") is D-039; the code then
# checks the ids against the retrieved documents (D-006).
ANSWER_INSTRUCTIONS = load_prompt("answering/answer_instructions.txt")
