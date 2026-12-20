# Note: architecture, trade-offs, next steps

A prototype that answers parents' questions about their children's health from 26 curated pages of the Società Italiana di Pediatria, with links to them, and says so when they don't cover a question. Decisions are numbered D-xxx in [`DECISIONS.md`](../DECISIONS.md).

## Architecture

```
question (+ last 3 exchanges) → warning-sign rules OR classifier (+ follow-up rewrite)
  → retrieval → structured answer → citation check in code → answer + fixed disclaimer
```

- **One FastAPI service, a fixed workflow** (D-002, D-022): route → task → functions. Each step has one job and a test; no agent decides the path.
- **Input checks before any retrieval** (D-016, D-044, D-045): 14 regex rules on warning-sign *situations* send the parent straight to a fixed message with 112 first, with no model call; a small classifier (`gpt-6.1-terra`) catches paraphrases and off-topic requests and, in a conversation, rewrites a follow-up into a standalone question (D-047).
- **Grounded answer** (D-041): the closest documents by embedding similarity (numpy, in memory) go to `gpt-6.2-sol`, which returns structured output: text, coverage, ids of the documents used, language. The code checks the ids against what was retrieved, builds the links from the index and appends the disclaimer.
- **Offline package**: builds the index and runs the evaluation, 56 questions in nine categories (10 held out), scored by code checks and an LLM judge (D-037). Latest run: development 43/46, held-out 10/10.
- **Demo app**, separate from the service (D-042): runs the unchanged task with a recording client and shows every step, with preset scenarios and the evaluation.

In detail: components and the path of a request in the [README](../README.md#2-architecture) (§2) and, file by file, in [`CODE_WALKTHROUGH.md`](CODE_WALKTHROUGH.md); every check, who decides it and what measures it in [`SAFETY_AND_GROUNDING_CHECKS.md`](SAFETY_AND_GROUNDING_CHECKS.md); results per category in [README §5](../README.md#5-evaluation). Why the knowledge base, the search and the evaluation are built this way: [`KNOWLEDGE_BASE_AND_RETRIEVAL.md`](KNOWLEDGE_BASE_AND_RETRIEVAL.md), [`EVALUATION.md`](EVALUATION.md).

## Trade-offs

Each one with its alternatives in [`DECISIONS.md`](../DECISIONS.md).

- **A fixed workflow, not an agent** (D-022). Predictable, cheap and testable step by step; it cannot plan around an unexpected question, which a health assistant should not do anyway.
- **The code guarantees, the model proposes.** The model cites ids and the code checks them, so a link cannot be invented; urgent, off-topic and failure answers are fixed texts (D-005, D-006, D-017). The price is rigid wording in those messages.
- **Recall on urgency over precision** (D-016). Rules OR classifier: a missed emergency costs more than an unneeded referral. The cost shows in the evaluation: a dose question about wheezing is sent to the urgent message, which does not tell the parent to ask the pediatrician.
- **Depth over breadth** (D-027, D-035). 26 short pages, curated and indexed whole: no chunking, no extraction errors, retrieval hit@1 28/28. The corpus has no SIN pages yet, and coverage is narrow by design.
- **One classifier call for routing and follow-ups** (D-047). No extra latency; the code, not the model, decides when the rewrite is used. A wrong rewrite and a wrong category can come from the same mistake.
- **An LLM judge instead of human labels** (D-037). Most criteria check faithfulness to the SIP pages, not medical correctness, so they need careful reading rather than clinical expertise; a second model reviewed a sample of verdicts to check the criteria were applied as written. What does need a clinician (the warning-sign list, the fixed texts) is in the next steps.

## What I'd do next

To make the prototype more trustworthy:

1. Urgent questions written independently of the warning-sign list. The current ones predate the rules but come from the same list, so each matches a rule: the classifier's recall on emergencies still needs testing on its own.
2. Several runs per milestone, to separate real changes from run-to-run variation.
3. A dose check in code on every answer (D-019): the prompt forbids doses and the evaluation found none, but nothing enforces it.

To turn it into a product:

4. **Clinical ownership.** Pediatricians review the warning-sign rules, the fixed texts and a sample of the judge's verdicts. They also curate the knowledge base: what goes in, how long documents are split, and what changes when a source is updated.
5. **A wider knowledge base.** SIN pages and more SIP content, ingested by a scheduled job that detects changed pages and sends them to editorial review.
6. **Better retrieval, one refinement at a time,** each added only when the evaluation shows the failure it fixes and measured before and after (D-033; options and reasons in [`KNOWLEDGE_BASE_AND_RETRIEVAL.md`](KNOWLEDGE_BASE_AND_RETRIEVAL.md#6-refinements-chosen-only-after-measuring-d-033)):
   - metadata (topic, age group, audience, year) to filter or boost documents when several cover the same topic for different ages;
   - a document card: a summary and the questions a parent might ask, generated at ingestion and embedded for search only, to close the gap between parents' words and the pages' words;
   - hybrid search, embeddings plus BM25 merged with Reciprocal Rank Fusion, for medicine names and acronyms;
   - [Parent-Child retrieval](KNOWLEDGE_BASE_AND_RETRIEVAL.md#7-next-parent-child-retrieval-d-033-d) for longer or multi-topic documents: search on sections, answer from the whole page;
   - reranking of the candidates once the right document often falls outside the top three;
   - a relative abstention signal (how far the best document stands out), calibrated on examples kept apart from the test set;
   - a vector database once metadata filters or incremental updates are needed (D-024).
7. **Tracing every step on a dedicated service** (e.g. Langfuse, self-hosted so health data stays inside): the rule that matched, the classifier's verdict and rewrite, the documents retrieved with their scores, the answer, the citation check, the outcome, the prompt versions, tokens, latency and cost.
8. **An interface to browse traces and monitor metrics:** outcome rates (urgent, not covered, out of scope, unavailable), citation-check failures, latency and cost per answer, with alerts when a rate drifts. A reviewer opens any answer and sees why it went the way it did.
9. **A continuous improvement loop.** Parents flag unhelpful answers; the judge scores a sample of real traces every day; reviewed traces become new test cases. The evaluation runs on every change to prompts, models or retrieval and blocks regressions, with each prompt version linked to its result.
10. **Health data of minors.** Data protection impact assessment, pseudonymised traces, retention rules, server-side sessions, data kept in the EU. Every record linked to a user (conversations, traces, feedback) can be found and deleted on request, as the GDPR right to erasure requires, so traces carry a pseudonymous user id from the start. Plus a regulatory check that the assistant, which gives information and not diagnoses, stays outside the medical-device rules.
11. **Resilience and reach.** Retries and a fallback provider, rate limits against abuse.

What the demo simplifies and what production would use instead: [`DEMO_SIMPLIFICATIONS.md`](DEMO_SIMPLIFICATIONS.md); ideas set aside: [`FUTURE_WORK.md`](FUTURE_WORK.md).

How the coding agent was used, and what was corrected, is in [`AGENT_LOG.md`](AGENT_LOG.md).
