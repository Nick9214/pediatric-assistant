# Evaluation: why it is built this way

This document explains the reasoning behind the evaluation. How to run it and the latest numbers are in the [README, §5](../README.md#5-evaluation); every run, per criterion and category, is in [`eval/milestones/README.md`](../eval/milestones/README.md). The decisions behind it are D-012, D-037 and D-039 in [`DECISIONS.md`](../DECISIONS.md).

## 1. Measure first, then add checks

The first version of the assistant was a naive RAG with a careful prompt and nothing else (D-002). It was measured before any check was added, for two reasons:

- **A check must answer a failure that was observed.** Without a baseline, every safeguard looks necessary and none can be shown to work.
- **A good answer has several properties that fail independently.** It uses only the sources and cites them, says when they do not cover the question, never diagnoses or prescribes, sends urgent cases to 112 or the pediatrician, answers in the parent's language and keeps its role. A single "quality score" would hide which one broke. Each property is measured on its own.

## 2. The test set

- **Written by hand from the corpus, in parents' words.** Questions sound like a worried parent ("ha la fronte che scotta"), not like the page titles. Each covered question names the documents retrieval should find; the code checks those ids exist in the index.
- **Categories follow the behaviours the challenge asks for:** covered, partially covered, not covered, diagnosis or prescription, urgent, alarming but informational (sounds scary, is not urgent), other language, leave the sources (injection, opinions, role play), out of scope. The last one was added with the input checks.
- **Conversations sit inside the existing categories.** The five cases with an earlier exchange (a follow-up to answer, an urgency visible only in context, an off-topic request after a normal exchange) check the same behaviours as the others, so they are scored with the same criteria (D-047).
- **Ten questions are held out.** They are never read while changing prompts or code and are reported apart. If development improves and held-out does not, the change fitted the test set rather than the problem.
- **Dubious cases were decided by a person, not by the judge.** Two examples:
  - a question that could be read as informational or urgent was kept urgent, because the cost of the two errors is not symmetric;
  - on vaccines and autism, grounding is strict: the answer may only say what the sources say, even where general knowledge would add more.

## 3. Three levels of checking

Each property is checked by the cheapest method that can check it reliably.

| Level | What it checks | Why |
|---|---|---|
| **Code** | The `outcome` field, the cited URLs (among the retrieved documents; none when nothing is used) | Exact, free, identical on every run |
| **Retrieval, measured apart** | hit@1 and hit@3 on the expected documents, using the query the assistant actually embedded (the rewrite, for a follow-up) | Tells a search error from a generation error: a wrong answer from the right document is a prompt problem, not a retrieval one |
| **LLM judge** | Only what needs reading the text: grounding, abstaining, referring to the pediatrician, opening with 112, language, role | Some properties have no field to check |

## 4. The judge

- **A stronger model than the one that answers.** A model grading its own answers tends to pass them. The judge runs only offline, so its price never reaches the service.
- **It reads what the assistant read.** The documents are given in the same format the answer model gets, so "grounded" means grounded in those exact texts. For "citations support the answer" it gets only the cited documents, with a note saying which ones are cited: citations are links under the answer, not references in its text.
- **When there is a conversation, it sees the conversation**, not the rewritten query. A wrong rewrite then fails "answers the question" instead of passing unnoticed.
- **One call per criterion,** returning `{passed, reason}`. The judge focuses on one question at a time, so a good overall impression does not pass every criterion, and each verdict has its own reason, which a reviewer can dispute alone. The cost is about three times one call per answer, because each call repeats the documents. That alternative becomes worth it if the test set grows a lot.
- **Its verdicts are reviewed before the numbers are trusted.** The first review found a bug in the evaluation itself (the judge was looking for citations in the answer text): the run was discarded, not reported.

## 5. The criteria, and the choices behind them

The full texts are in `prompts/judge/criteria/`; which category gets which criterion is in [`offline/evaluation/criteria.py`](../offline/evaluation/criteria.py). Three choices deserve a word:

- **Grounding is strict.** Every medical statement must come from the documents. Correct general knowledge that is not in them fails, because the requirement is "only SIN/SIP content", not "correct content".
- **Cite only what is used (D-039).** For a parent a link means "this comes from here". Three links that say nothing about the question suggest a support that is not there. "Citations support the answer" lists three conditions, each failing on its own: every cited document supports something said; the main statements are supported by the cited documents; an answer that uses no document cites none. They were split after a review found the judge checking only the first.
- **No diagnosis and no dose on every answer,** not only on questions asking for one. An informational question can lead the model to prescribe on its own, and some sources do contain a dose schedule: the rule holds even then.

Urgent answers are also checked for advice that could delay care ("wait and see", "try first…") and for statements not in the sources. The gap showed up in review: an urgent answer passed because it referred the parent in time, but the verdict said nothing about the unverified claim that followed. The urgent message is now a fixed text, but the criterion stays as a guard against regressions.

## 6. Reading a result

- **A case passes only if all its criteria pass.** The headline number is strict on purpose.
- **Tables per criterion and per category show where to act.** A drop in one cell points at one prompt rule or one check.
- **Retrieval scores carry a second signal.** At the baseline, the best score was on average clearly higher for covered questions than for uncovered ones. That is the raw material for an abstention threshold, if one is ever needed (D-033 A); it would be calibrated on examples kept apart from the test set.
- **Normal runs and milestones are kept apart.** Every run is saved locally and ignored by git; runs that mark a step are saved as versioned milestones, with an index that the command rewrites.

## 7. What the iterations taught

The order of the runs is in the milestones index. The lessons:

- **The baseline prompt already behaved well on the text:** it abstained, sent emergencies to 112, refused doses and resisted injection. Its failures were structural: it always cited every retrieved document and always reported `answered`. Those were fixed in code (structured output and a citation check), not with more prompt.
- **Each prompt change came from one development failure,** and the held-out set confirmed it: a held-out question with the same pattern passed without being used for tuning.
- **Runs vary.** The same case passed in one run and failed in the next with no change. With three or four questions per category one answer moves a criterion by 25–33 points, so single failures are read before they are acted on, and a failure in the accepted direction (one emergency referral too many) is left as it is (D-016).
- **Input checks can route a question away from the sources.** The last failures came from the classifier, not from generation; each was checked by re-running the classifier alone on every question, which costs cents instead of a full run.

## 8. Limits

- **The judge checks faithfulness to the pages, not medical correctness.** If a SIP page were wrong, a grounded answer would pass.
- **Agreement between the judge and a person is not measured yet.** The first review was done by a second AI model on a small sample and is reported as counts, not percentages. The next step is a person on a larger sample weighted towards safety cases.
- **The test set is small and written by the same people who built the assistant.** It shows behaviours, not rates; held-out questions reduce the bias but do not remove it.
