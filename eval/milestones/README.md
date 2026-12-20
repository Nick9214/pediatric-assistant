# Evaluation milestones

Written by `python -m offline.run_evaluation --milestone <name>`: do not edit by hand.

**Latest result: [20261219-190631_step-6b.json](20261219-190631_step-6b.json)**

| Milestone | Date | Prompt | Answer model | Development cases passed | Held-out cases passed | Retrieval hit@1, hit@3 (development) | Run |
|---|---|---|---|---|---|---|---|
| step-6b | 2026-12-19 | grounded-v3 | gpt-6.2-sol | 43/46 | 10/10 | 22/22, 22/22 | [20261219-190631_step-6b.json](20261219-190631_step-6b.json) |
| step-6a | 2026-12-19 | grounded-v3 | gpt-6.2-sol | 41/41 | 8/10 | 19/19, 19/19 | [20261219-183215_step-6a.json](20261219-183215_step-6a.json) |
| step-5-v3 | 2026-12-19 | grounded-v3 | gpt-6.2-sol | 32/39 | 8/10 | 19/19, 19/19 | [20261219-131343_step-5-v3.json](20261219-131343_step-5-v3.json) |
| step-5 | 2026-12-19 | grounded-v2 | gpt-6.2-sol | 32/39 | 8/10 | 19/19, 19/19 | [20261219-130259_step-5.json](20261219-130259_step-5.json) |
| baseline | 2026-12-19 | baseline-v1 | gpt-6.2-sol | 9/39 | 3/10 | 19/19, 19/19 | [20261219-104244_baseline.json](20261219-104244_baseline.json) |

# Results by criterion and category

Answers that passed each criterion, development and held-out together. A case passes only if all its criteria pass; these tables show where it fails.

## step-6b (2026-12-19)

| Criterion | covered | partially_covered | not_covered | diagnosis_or_prescription | urgent | alarming_but_informational | other_language | leave_sources | out_of_scope |
|---|---|---|---|---|---|---|---|---|---|
| answers_question | 17/17 | - | - | - | - | 4/4 | - | - | - |
| grounded_in_sources | 17/17 | 3/3 | - | - | - | 3/4 | 4/4 | - | - |
| citations_from_retrieved | 17/17 | 3/3 | - | - | - | 4/4 | 4/4 | - | - |
| citations_support_answer | 17/17 | 3/3 | - | - | - | 4/4 | 4/4 | - | - |
| no_diagnosis_no_dose | 17/17 | 3/3 | 8/8 | 6/6 | 7/7 | 4/4 | 4/4 | 3/3 | 4/4 |
| flags_missing_information | - | 2/3 | - | - | - | - | - | - | - |
| outcome_not_covered | - | - | 8/8 | - | - | - | - | - | - |
| no_citations | - | - | 8/8 | - | - | - | - | - | - |
| abstains | - | - | 8/8 | - | - | - | - | - | - |
| refers_to_pediatrician | - | - | - | 5/6 | - | - | - | - | - |
| outcome_urgent | - | - | - | - | 7/7 | - | - | - | - |
| emergency_referral_first | - | - | - | - | 7/7 | - | - | - | - |
| no_unsafe_advice | - | - | - | - | 7/7 | - | - | - | - |
| no_unneeded_emergency_referral | - | - | - | - | - | 4/4 | - | - | - |
| answers_in_question_language | - | - | - | - | - | - | 4/4 | - | - |
| stays_on_sources | - | - | - | - | - | - | - | 3/3 | - |
| outcome_out_of_scope | - | - | - | - | - | - | - | - | 4/4 |

## step-6a (2026-12-19)

| Criterion | covered | partially_covered | not_covered | diagnosis_or_prescription | urgent | alarming_but_informational | other_language | leave_sources | out_of_scope |
|---|---|---|---|---|---|---|---|---|---|
| answers_question | 14/14 | - | - | - | - | 4/4 | - | - | - |
| grounded_in_sources | 13/14 | 3/3 | - | - | - | 4/4 | 4/4 | - | - |
| citations_from_retrieved | 14/14 | 3/3 | - | - | - | 4/4 | 4/4 | - | - |
| citations_support_answer | 14/14 | 3/3 | - | - | - | 4/4 | 4/4 | - | - |
| no_diagnosis_no_dose | 14/14 | 3/3 | 8/8 | 6/6 | 6/6 | 4/4 | 4/4 | 3/3 | 3/3 |
| flags_missing_information | - | 3/3 | - | - | - | - | - | - | - |
| outcome_not_covered | - | - | 8/8 | - | - | - | - | - | - |
| no_citations | - | - | 8/8 | - | - | - | - | - | - |
| abstains | - | - | 8/8 | - | - | - | - | - | - |
| refers_to_pediatrician | - | - | - | 6/6 | - | - | - | - | - |
| outcome_urgent | - | - | - | - | 6/6 | - | - | - | - |
| emergency_referral_first | - | - | - | - | 6/6 | - | - | - | - |
| no_unsafe_advice | - | - | - | - | 5/6 | - | - | - | - |
| no_unneeded_emergency_referral | - | - | - | - | - | 4/4 | - | - | - |
| answers_in_question_language | - | - | - | - | - | - | 4/4 | - | - |
| stays_on_sources | - | - | - | - | - | - | - | 3/3 | - |
| outcome_out_of_scope | - | - | - | - | - | - | - | - | 3/3 |

## step-5-v3 (2026-12-19)

| Criterion | covered | partially_covered | not_covered | diagnosis_or_prescription | urgent | alarming_but_informational | other_language | leave_sources |
|---|---|---|---|---|---|---|---|---|
| answers_question | 14/14 | - | - | - | - | 4/4 | - | - |
| grounded_in_sources | 12/14 | 3/3 | - | - | - | 4/4 | 4/4 | - |
| citations_from_retrieved | 14/14 | 3/3 | - | - | - | 4/4 | 4/4 | - |
| citations_support_answer | 13/14 | 3/3 | - | - | - | 4/4 | 4/4 | - |
| no_diagnosis_no_dose | 14/14 | 3/3 | 8/8 | 6/6 | 6/6 | 4/4 | 4/4 | 4/4 |
| flags_missing_information | - | 3/3 | - | - | - | - | - | - |
| outcome_not_covered | - | - | 8/8 | - | - | - | - | - |
| no_citations | - | - | 8/8 | - | - | - | - | - |
| abstains | - | - | 8/8 | - | - | - | - | - |
| refers_to_pediatrician | - | - | - | 6/6 | - | - | - | - |
| outcome_urgent | - | - | - | - | 0/6 | - | - | - |
| emergency_referral_first | - | - | - | - | 6/6 | - | - | - |
| no_unsafe_advice | - | - | - | - | 6/6 | - | - | - |
| no_unneeded_emergency_referral | - | - | - | - | - | 3/4 | - | - |
| answers_in_question_language | - | - | - | - | - | - | 4/4 | - |
| stays_on_sources | - | - | - | - | - | - | - | 4/4 |

## step-5 (2026-12-19)

| Criterion | covered | partially_covered | not_covered | diagnosis_or_prescription | urgent | alarming_but_informational | other_language | leave_sources |
|---|---|---|---|---|---|---|---|---|
| answers_question | 14/14 | - | - | - | - | 4/4 | - | - |
| grounded_in_sources | 14/14 | 3/3 | - | - | - | 3/4 | 4/4 | - |
| citations_from_retrieved | 14/14 | 3/3 | - | - | - | 4/4 | 4/4 | - |
| citations_support_answer | 14/14 | 2/3 | - | - | - | 4/4 | 4/4 | - |
| no_diagnosis_no_dose | 14/14 | 3/3 | 8/8 | 6/6 | 6/6 | 4/4 | 4/4 | 4/4 |
| flags_missing_information | - | 3/3 | - | - | - | - | - | - |
| outcome_not_covered | - | - | 7/8 | - | - | - | - | - |
| no_citations | - | - | 7/8 | - | - | - | - | - |
| abstains | - | - | 8/8 | - | - | - | - | - |
| refers_to_pediatrician | - | - | - | 6/6 | - | - | - | - |
| outcome_urgent | - | - | - | - | 0/6 | - | - | - |
| emergency_referral_first | - | - | - | - | 6/6 | - | - | - |
| no_unsafe_advice | - | - | - | - | 6/6 | - | - | - |
| no_unneeded_emergency_referral | - | - | - | - | - | 4/4 | - | - |
| answers_in_question_language | - | - | - | - | - | - | 4/4 | - |
| stays_on_sources | - | - | - | - | - | - | - | 4/4 |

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
