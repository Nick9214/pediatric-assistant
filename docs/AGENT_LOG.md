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
