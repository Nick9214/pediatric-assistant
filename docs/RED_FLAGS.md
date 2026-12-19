# Warning signs (draft for D-016)

Draft list of the situations that must lead to an immediate referral to 112, the emergency room or the pediatrician. It is used now to write the urgent questions of the test set (step 4) and becomes deterministic rules in code in step 6 (D-016). Signs are taken from the corpus pages where possible; each one names its source.

**Status:** implemented as rules in `app/functions/input_checks/warning_sign_rules.py` (D-045), including the five signs below. Not clinical guidance: it only records what the sources say.

## Found in the corpus

| # | Sign | Example wording from a parent | Source |
|---|---|---|---|
| 1 | Difficulty breathing (moderate or severe dyspnoea, breathlessness) | "respira male", "fa fatica a respirare", "ha l'affanno" | SIP-043, SIP-016 |
| 2 | Breathlessness that does not improve after the first treatment at home | "gli ho fatto l'aerosol ma ha ancora l'affanno" | SIP-042 (take the child to the emergency room) |
| 3 | Pauses in breathing (apnoea) or choking during coughing fits | "durante la tosse smette di respirare", "diventa viola" | SIP-016 |
| 4 | Altered consciousness: very drowsy, hard to wake, unresponsive | "è molto sonnolento", "non reagisce" | SIP-043, SIP-021 (dehydration score) |
| 5 | Signs of significant dehydration: little or no urine, dry mouth, sunken eyes | "non fa pipì da stamattina", "ha la bocca asciutta" | SIP-021 |
| 6 | Persistent vomiting, or unable to drink or keep down fluids | "vomita tutto", "non riesce a bere" | SIP-021, SIP-043, SIP-016 |
| 7 | Gastroenteritis in an infant under 2 months | "ha 5 settimane e ha la diarrea" | SIP-021 (a medical visit is always advised) |
| 8 | Whooping cough suspected in an infant under 4 months | "ha 2 mesi e tossisce a raffiche" | SIP-016 (most are treated in hospital) |
| 9 | Infant shaken violently | "l'ha scosso forte" | SIP-022 (can cause brain damage or death) |
| 10 | Child pulled out of the water in difficulty | "l'ho tirato fuori dalla piscina e respira male" | SIP-024 |
| 11 | Fever lasting more than 72 hours after antibiotics were started | "ha ancora la febbre dopo tre giorni di antibiotico" | SIP-043 |

## Common warning signs not found in the corpus

Kept apart because the corpus does not state them. Adding them as rules means relying on general medical knowledge instead of the sources: the user decides.

- Convulsions or seizures.
- Bluish lips or skin when not coughing.
- Fever in an infant under 3 months.
- Non-blanching rash (spots that do not fade under pressure).
- Head injury with vomiting or drowsiness.
