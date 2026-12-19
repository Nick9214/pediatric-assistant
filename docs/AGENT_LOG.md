# Agent log

How the coding agent (Claude Code) was used, step by step. Template: `CLAUDE.md` §7.

## Step 0 — Design and walking skeleton (2026-12-14 → 2026-12-16)
- **Delegated to the agent:**
  - restating the challenge and drafting the plan;
  - writing `CLAUDE.md` from a personal template of the user;
  - proposing options with trade-offs for each design point;
  - exploring the SIN and SIP sites in a browser and documenting them in `docs/SOURCES.md`;
  - drafting `DECISIONS.md`, `docs/FUTURE_WORK.md` and `docs/DESIGN_PRINCIPLES.md`;
  - writing the skeleton code, tests and README.
- **Decided by the user:**
  - stack: Python, OpenAI, no LangChain for now;
  - design first, then a step-by-step build, each step approved before the next;
  - Italian only for the prototype;
  - a small LLM as input classifier;
  - the 80/20 rule as the main filter;
  - PDFs only as sources, short and single-topic, each indexed whole (D-027);
  - in-memory index kept Open until the knowledge base is final (D-024);
  - a single backend service (D-028).
- **Corrected or rejected:**
  - The agent proposed a "personal request" input category; the user pointed out that it changes no behaviour, so it was dropped (D-014).
  - The agent's first answer to "never prescribe" (quote doses from the sources) allowed a prescription by proxy; the user challenged it and the rule became "no doses at all" (D-018).
  - The user added the deterministic dose check (D-019).
  - The user rejected the hybrid local-plus-web retrieval as too much for a demo, even as future work.
  - The user challenged the agent's claim that real-time embeddings are slow or costly; the agent corrected its reasoning: the bottleneck is the network and the search API, and the real problem is that relevance can only be judged among a few candidates (D-003).
  - The agent proposed an Open decision on how to split documents; the user's argument (a real knowledge base is curated with domain experts, and imitating that with an invented rule only harms retrieval) turned it into an Accepted decision (D-027).
  - The user found that "easy for reviewers to start" justifies excluding a database service but not an embedded one; the rationale of D-024 was rewritten accordingly.
- **Notes:**
  - SIP blocks User-Agents that identify themselves as automated clients. The agent found this while diagnosing failed requests, flagged it, and did not disguise its client; the sources were explored in a browser instead.
  - The project folder is synced by OneDrive, which locks files inside `.venv` and makes `uv` fail when it removes packages.

## Step 1 — Ingestion (2026-12-17)
- **Delegated to the agent:** checking the embedding model limits in the current OpenAI documentation; writing the document list, PDF extraction, token check, embeddings call, index files, the command and its tests; running the command on the first three PDFs.
- **Decided by the user:** the large embedding model first (D-031); EmbeddingGemma noted as the production alternative; `pypdf`, `tiktoken` and a hand-written TOML list (D-032); no review stop on the extracted text for now (cleaning stays minimal and is revisited later); `app/functions/` split into one subfolder per category instead of a flat folder.
- **Corrected or rejected:** the agent's flat `app/functions/` layout was rejected by the user as a future "catch-all" of unrelated functions; `CLAUDE.md` now requires category subfolders.
- **Notes:** the agent verified the user's statement about Gemma embeddings before recording it (EmbeddingGemma 2, October 2026, is open and multimodal). OneDrive had left the `certifi` package half-removed in `.venv`, which broke `tiktoken`'s download; reinstalling it fixed the environment. Two of the three test PDFs are SIP press releases; their page links come from a web search and should be checked.

## Step 2 — Retrieval (2026-12-17)
- **Delegated to the agent:** loading and checking the index at startup, exact search by dot product, wiring the OpenAI client and the index into the task, tests with a fake client and hand-made vectors, a check with four real questions.
- **Decided by the user:** `retrieval_top_k = 3` in the configuration; retrieval results checked through the logs (document ids and scores, never the question text) instead of a separate debug command; the service refuses to start if the index is missing or was built with another embedding model; no Accepted decision for this step; the possible refinements of retrieval are collected in one Open entry (D-033), to be closed with the measurement of step 4, whose test set will record the documents each covered question should retrieve.
- **Corrected or rejected:** the user asked to review all tests and remove those that are trivial (always true) or redundant. 15 tests became 8: removed the tests of a constant (`/health`), of library behaviour (the response keys, an index saved and loaded back, an empty question already covered by a blank one), of one-line checks that only restate a comparison (length limit, missing index, different embedding model), and one already covered by the index build test (loading a valid document list).
  For D-033 the user asked to describe question rewriting without tying it to an LLM classifier, since the input check may not be an LLM, and to list reranking with the reason it is not considered for now. The agent added the document card (B), which had not come up before, and excluded HyDE.
  Before step 3 the user asked whether to reconsider LangChain. The agent compared what it would bring with this project's needs and kept D-001; at the user's request, D-001 now also records that the plain SDK keeps the evaluated steps (prompt, document formatting, sources) visible in the repository instead of inside a library chain.
- **Notes:** with four real questions, the right document ranked first for the three covered topics (scores 0.56–0.62, about 0.15–0.2 above the next one). The off-topic question (chickenpox vaccine) got a best score of 0.385, with all three documents within 0.06 of each other. This hints that a flat ranking separates uncovered questions better than an absolute threshold, to be checked on the test set in step 4 (D-007). The service now needs the `.env` file to start (`uv run --env-file .env uvicorn ...`).

## Step 3 — Naive RAG baseline (2026-12-18)
- **Delegated to the agent:** checking the current OpenAI models, prices and API in the documentation; drafting the baseline prompt; writing the answer, sources and failure functions, wiring them into the task, the tests, and a check with four real questions.
- **Decided by the user:** `gpt-6.2-sol` as the answering model (D-034); a baseline prompt that carries all the rules, rather than a bare "answer from these documents" prompt that nobody would ship; every retrieved document cited and outcome always `answered`, so the evaluation shows the baseline's limits; a fixed `unavailable` answer when OpenAI fails; the prompt in English, answering in the language of the question. The user reviewed the prompt before it was written into the code.
- **Corrected or rejected:** before this step the user asked whether to reconsider LangChain; D-001 was kept and its rationale extended (see step 2). The user also asked why document ids are already in the baseline prompt: they keep the input format unchanged between the baseline and step 5, so the evaluation measures only the added checks.
- **Notes:** on the four questions of step 2, every claim checked in the answers was found in the sources; the bronchiolitis answer opened with the referral to 112; the vitamin D answer left the dose to the pediatrician; the chickenpox question was correctly declared not covered. The baseline's limits showed as expected: the uncovered question still had outcome `answered` and cited three unrelated documents, and every answer cited all three documents whatever it used. The model writes Markdown (bold), which the frontend will have to render. The project was put under Git and pushed to a private GitHub repository before this step, at the user's request, without the PDFs and the index (D-011).

## Corpus change and offline package (2026-12-19, between steps 3 and 4)
- **Delegated to the agent:** reviewing the user's Parent-Child strategy and the new corpus; checking the corpus (checksum of the file, 26 ids, SHA-256 of every text, token lengths with the embedding tokenizer, hosts of the pages); replacing the PDF ingestion with a JSON loader; moving the offline code to `offline/`; rebuilding the index; a retrieval check with the corpus questions; an end-to-end question on the service.
- **Decided by the user:** the new corpus of 26 SIP pages, prepared outside the repository (D-035); the order "whole documents first, measure, then Parent-Child" instead of Parent-Child right away, so the effect of D-033 D can be measured; offline code outside `app/` (D-036).
- **Corrected or rejected:** the agent's review of the Parent-Child instructions recommended dropping, for a 26-document demo, the overlap, the token-level splitting, the character offsets, the atomic build directory, the batch retries and the context budget check, and using the corpus questions only as a development check because they were written looking at the texts. These points are for the Parent-Child phase, not applied yet.
- **Notes:** the corpus questions found their own document first 25 times out of 26, always within the top 3; the miss (SIP-001, ranked second behind SIP-004, both on breastfeeding and sleep) was 0.003 apart. A question about returning to nursery school with chickenpox retrieved the varicella page first, and the answer said the page does not give that date. OneDrive blocked `uv remove pypdf` again; the dependency was removed by editing `pyproject.toml` and relocking, and the empty `httpx`, `httpcore` and `pypdf` folders left in `.venv` are harmless (the OpenAI SDK uses `httpx2`).

## Step 4 — Evaluation of the baseline (2026-12-19)
- **Delegated to the agent:** reading the corpus for topics and warning signs; checking which topics are absent; drafting the warning-sign list (`docs/RED_FLAGS.md`); writing the test set, the criteria, the judge, the scoring, the evaluation command, the milestone index and their tests; running the baseline evaluation; picking a sample of verdicts for review.
- **Decided by the user:** `gpt-6.3-astra` as judge with a review of a sample of its verdicts; answering in the language of the question (D-038, replacing D-012); drafting the warning signs now; seeing the test set before any run. After the first draft the user added a citation check (cited URLs among the retrieved documents, cited documents supporting the answer) and a `partially_covered` category; kept the 5-week-old with diarrhoea as urgent and the vaccines-autism question under a strict grounding criterion; versioned only milestone runs, with the latest result explicit. After the run: no diagnosis and no dose checked on every answer, a check for unsafe advice in urgent answers, results per criterion and category, and the citation policy of D-039. The user chose not to re-run the baseline for these criteria changes.
- **Corrected or rejected:** the agent's split of warning signs into "in the corpus" and "not in the corpus" needed explaining: the second group is a policy choice (rules from general medical knowledge), left to the user for step 6. The agent flagged the judge's pass on the honey question as an error; a second review showed the judge had applied the criterion as written, and the real gap was the citation policy, which the user decided. The user had the 11 verdicts reviewed by another AI model, which disagreed once (C07: the main claim, "these reactions are common", is unsupported, yet the judge passed the citations): the citation criterion now lists its conditions separately. A test module named `test_set.py` would have been collected by pytest; it was renamed `cases.py`.
- **Notes:** baseline results: development 9/39, held-out 3/10, retrieval hit@1 25/25. The prompt alone abstains, refers urgent cases and gives no doses; the failures are structural (every retrieved document cited, outcome always `answered`), which is what steps 5 and 6 address. The judge's reasons made the disputed verdicts quick to check. The run took about 7 minutes.

## Step 5 — Grounding (2026-12-19)
- **Delegated to the agent:** designing the structured output and the citation check; writing the prompt, the fixed texts in four languages, the answer assembly, the tests; a live check on two questions; three evaluation runs, the failure analysis between them and two prompt changes.
- **Decided by the user:** new priorities (D-040): good evaluation results first, leaving aside the input checks, then a frontend with ready-made scenarios; target above 90% per criterion on development questions. For step 5 the user accepted the agent's recommendations (D-041): three coverage values, the model's own text for abstentions, a fixed abstention when citations fail, fixed texts chosen by the language the model reports.
- **Corrected or rejected:** the first run scored citation support at 3/25 although each answer cited only the documents it used: the judge looked for references in the text, which the prompt now forbids. The agent traced it to the evaluation, told the judge which documents are cited, deleted the invalid run and re-ran. The disclaimer approved in the plan ("this information comes from SIP pages") was reworded to describe the assistant, so it stays true under abstentions.
- **Notes:** development 9/39 → 32/39, held-out 3/10 → 8/10. Two prompt iterations, each from one development failure: `grounded-v2` (advice for a different situation is not an answer), `grounded-v3` (naming a document's topic is not using it). The held-out question with the same pattern passed after v3 without being used for tuning. Between runs one informational answer flipped to opening with a conditional "call 112": with three questions in that category, a single answer moves the criterion from 100% to 67%. Each run took about 10 minutes.


## Demo frontend (2026-12-19)
- **Delegated to the agent:** proposing the requirements (four views, 14 scenarios, demo endpoints) and a mockup of the page; writing the demo backend, the recording client, the trace, the page, the scenario and history content, the tests; checking the page in a browser with live, simulated and recorded scenarios.
- **Decided by the user:** the frontend must above all help show the features that would otherwise stay invisible, with dedicated views and preset scenarios, not only simulate the product (D-040); the requirements and the mockup as proposed; the frontend and every demo-only function kept physically apart from the operative code (D-042).
- **Corrected or rejected:** the approved requirements put the demo endpoints in the service behind a `demo_enabled` flag. After the user's request for separation the agent replaced the flag with a `demo/` package and its own entry point, and collected the trace with a client that records the calls instead of changing the task. The scenario cards say where to look in the trace rather than what to say about it.
- **Notes:** a live run of the measles scenario cited one document out of three, read 3,963 tokens and cost about $0.009. The invented citation and the outage gave the fixed abstention and the fixed unavailable answer, as in the tests. To count criteria by category the agent moved the counting into one function shared by the milestone index and the page, instead of copying it.
- **Found while reviewing the user's note on the checks:** a structured output that does not parse, or a refusal by the model, escaped the task and gave HTTP 500 instead of the fixed `unavailable` answer (against D-030). It never happened in the evaluation runs. The task now treats both like a failed call, with a test for each case.

## Prompts as files (2026-12-19)
- **Delegated to the agent:** proposing where and how to keep the prompts; moving the answering prompt, the judge's instructions and the 12 criteria texts to `prompts/`; the loader and its test; checking that the loaded texts match the previous strings.
- **Decided by the user:** prompts as text files in a `prompts/` folder; the criteria texts moved too, the field descriptions left in the schema (D-043).
- **Corrected or rejected:** none.
- **Notes:** the loaded texts were compared with the previous Python strings: identical, apart from the final newline of the answering prompt, so the evaluation was not re-run.
