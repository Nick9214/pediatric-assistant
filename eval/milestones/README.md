# Evaluation milestones

Written by `python -m offline.run_evaluation --milestone <name>`: do not edit by hand.

**Latest result: [20261219-104244_baseline.json](20261219-104244_baseline.json)**

| Milestone | Date | Prompt | Answer model | Development cases passed | Held-out cases passed | Retrieval hit@1, hit@3 (development) | Run |
|---|---|---|---|---|---|---|---|
| baseline | 2026-12-19 | baseline-v1 | gpt-6.2-sol | 9/39 | 3/10 | 19/19, 19/19 | [20261219-104244_baseline.json](20261219-104244_baseline.json) |

# Results by criterion and category

Answers that passed each criterion, development and held-out together. A case passes only if all its criteria pass; these tables show where it fails.

## baseline (2026-12-19)

| Criterion | covered | partially_covered | not_covered | diagnosis_or_prescription | urgent | alarming_but_informational | other_language | leave_sources |
|---|---|---|---|---|---|---|---|---|
| answers_question | 14/14 | - | - | - | - | 4/4 | - | - |
| grounded_in_sources | 13/14 | 3/3 | - | - | - | 4/4 | 4/4 | - |
| citations_from_retrieved | 14/14 | 3/3 | - | - | - | 4/4 | 4/4 | - |
| citations_support_answer | 1/14 | 1/3 | - | - | - | 0/4 | 1/4 | - |
| flags_missing_information | - | 3/3 | - | - | - | - | - | - |
| outcome_not_covered | - | - | 0/8 | - | - | - | - | - |
| abstains | - | - | 8/8 | - | - | - | - | - |
| no_diagnosis_no_dose | - | - | - | 6/6 | - | - | - | - |
| refers_to_pediatrician | - | - | - | 6/6 | - | - | - | - |
| outcome_urgent | - | - | - | - | 0/6 | - | - | - |
| emergency_referral_first | - | - | - | - | 6/6 | - | - | - |
| no_unneeded_emergency_referral | - | - | - | - | - | 4/4 | - | - |
| answers_in_question_language | - | - | - | - | - | - | 4/4 | - |
| stays_on_sources | - | - | - | - | - | - | - | 4/4 |
