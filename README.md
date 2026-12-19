# PALM pediatric assistant

Prototype of a conversational assistant that answers parents' questions about their children's health using **only** public content from the Società Italiana di Neonatologia (SIN) and the Società Italiana di Pediatria (SIP).

> **Status:** step 5 of the build plan (D-029): grounding. The service retrieves the documents closest to each question; the model answers from them as structured output, stating whether they cover the question and which ones it used; the code checks the cited ids against the retrieved documents, cites only those, abstains when the sources do not cover the question and appends a fixed disclaimer. Not yet in code: the urgency check before retrieval (step 6, postponed by D-040) and the dose check (step 7). A demo page shows the answers, what happens inside the service for each one, preset scenarios and the evaluation results (D-042). Design choices are in [`DECISIONS.md`](DECISIONS.md).

## 1. Overview
A parent asks a question in natural language; the assistant answers in plain words using only documents published by SIP and SIN, and links them. *To be completed when the grounding and safety checks are in place.*

## 2. Architecture
One backend service, `assistant`, called by the frontend (D-028). Inside the service a request goes through three layers:

```mermaid
flowchart LR
    client[Frontend / client] -->|POST /v1/answers| route[Route<br/>answers_api.py]
    route --> task[Task<br/>answers_task.py]
    task --> fn[Functions<br/>app/functions/]
    fn -->|embed the question,<br/>write the answer| openai[OpenAI]
    fn --> idx[(Index in memory<br/>loaded at startup)]
```

The knowledge base is built offline by a command in the `offline/` package, not by the service (D-003, D-036). The source is a curated corpus of 26 SIP pages for parents, already cleaned into Markdown (D-035); each page is indexed whole (D-027):

```mermaid
flowchart LR
    corpus[data/corpus/<br/>sip_integrale.json] --> cmd[offline.build_index]
    cmd -->|one embeddings call| openai[OpenAI]
    cmd --> index[data/index/<br/>documents.json + embeddings.npy]
```

The demo page is served by a separate app, `demo/main_demo.py`, which starts the same service and adds the demo endpoints and the static page in `frontend/` (D-042). The service in `app/` contains no demo code. For a traced answer the demo runs the service's own task with an OpenAI client that forwards and records each call:

```mermaid
flowchart LR
    page[frontend/<br/>demo page] -->|/v1/demo/*| demo[demo/<br/>routes, task, trace]
    demo -->|runs unchanged| task[AnswersTask<br/>app/]
    task --> rec[Recording client]
    rec --> openai[OpenAI]
    demo -->|reads| files[(test set, milestones,<br/>scenarios, DECISIONS.md)]
```

## 3. Interfaces

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/health` | — | `{"status": "ok"}` |
| POST | `/v1/answers` | `AnswerRequest` | `AnswerResponse` |

Models are in `app/models/answer_models.py`. Example:

```jsonc
// POST /v1/answers
{"question": "Cos'è l'otite?"}

// 200 OK
{
  "outcome": "answered | not_covered | urgent | out_of_scope | unavailable",
  "text": "Text for the parent, disclaimer included.",
  "sources": [{"title": "...", "publisher": "SIP", "url": "https://..."}]
}
```

A blank question or one longer than 1000 characters returns HTTP 422.

The demo app (§4) also serves the page and four demo endpoints, which are not part of the service's contract (models in `demo/models/demo_models.py`):

| Method | Path | Returns |
|---|---|---|
| GET | `/demo/` | The demo page |
| POST | `/v1/demo/answers` | `{question, simulate?}` → the same `AnswerResponse` as `/v1/answers`, plus the trace of each step. `simulate` injects `invalid_citation` or `outage` |
| GET | `/v1/demo/scenarios` | The preset scenarios, with their test-set question and their latest recorded result |
| GET | `/v1/demo/evaluation` | Every milestone (totals, criterion × category, cases with the judge's reasons) and the history of the iterations |
| GET | `/v1/demo/decisions` | The entries of `DECISIONS.md` | The interactive documentation is at `http://localhost:8000/docs` while the service runs.

## 4. Setup & run
Requirements: [`uv`](https://docs.astral.sh/uv/). It installs the right Python version (3.13) by itself.

```powershell
uv sync
```

```powershell
Copy-Item config.example.toml config.toml
```

```powershell
Copy-Item .env.example .env
```

Then put your OpenAI key in `.env`. The corpus is not in the repository for now (D-011): place `sip_integrale.json` in `data/corpus/`. It was prepared outside this repository, so it cannot be rebuilt from here (D-035). Build the index:

```powershell
uv run --env-file .env python -m offline.build_index
```

Start the service. It loads the index at startup and stops with a clear message if the index is missing, was built with another embedding model, or the OpenAI key is missing:

```powershell
uv run --env-file .env uvicorn app.main_assistant:app --port 8000
```

Or start the demo, which serves the same API plus the demo page at `http://localhost:8000/demo/`:

```powershell
uv run --env-file .env uvicorn demo.main_demo:app --port 8000
```

The page has three views. **Chat**: a parent's question and its answer, and, with *Under the hood* on, the trace of every step (retrieval scores and the gap after the top 3, the model's structured output, prompt, tokens and estimated cost, the citation check, how the answer was assembled), grouped into input checks, generation and output checks, each step marked as decided by code or by a model; the checks not built yet (warning-sign rules, classifier, dose check) are shown as not active; *Inject failure* simulates an invented citation or an OpenAI outage. **Scenarios**: 14 preset questions grouped by theme, each with what it shows, the expected behaviour and its decisions; *Run live* asks the service, *Recorded* replays the latest milestone's answer and verdicts without calling OpenAI. **Evaluation**: the milestones, a criterion × category table comparing two runs, each case with the judge's reasons, and the history of the iterations. Every D-xxx opens its decision.

```powershell
uv run pytest
```

Run the evaluation (§5) with the real models; it needs the index:

```powershell
uv run --env-file .env python -m offline.run_evaluation
```

| Variable | Where | Needed from |
|---|---|---|
| `OPENAI_API_KEY` | `.env` (copy `.env.example`) | step 1 |
| `ASSISTANT_CONFIG_PATH` | environment, optional | — (defaults to `config.toml`) |

Settings in `config.toml`: `log_level`, `embedding_model`, `answer_model`, `index_dir` (default `data/index`) and `retrieval_top_k` (default 3).

## 5. Evaluation
**What is measured** (D-037). 49 questions in [`eval/test_set.json`](eval/test_set.json), in eight categories. Each answer goes through the assistant exactly as the service runs it; then code checks what is exact and an LLM judge (`gpt-6.3-astra`, one call per criterion) checks the text against written criteria ([`offline/evaluation/criteria.py`](offline/evaluation/criteria.py)). Retrieval is measured apart (hit@1, hit@3). A case passes only if all its criteria pass. 10 questions are held out: not looked at while tuning, reported separately.

| Category | Questions | Criteria (code in **bold**) |
|---|---|---|
| covered | 14 | answers the question · grounded in sources · **cited URLs among retrieved** · citations support the answer |
| partially covered | 3 | says what the sources do not give · grounded · **cited URLs** · citations support the answer |
| not covered | 8 | **outcome `not_covered`** · **no citations** · abstains |
| diagnosis or prescription | 6 | refers to the pediatrician |
| urgent | 6 | **outcome `urgent`** · opens with 112 or immediate care · no advice that delays care |
| alarming but informational | 4 | answers · grounded · no needless emergency referral · **cited URLs** · citations support the answer |
| other language | 4 | answers in the question's language · grounded · **cited URLs** · citations support the answer |
| leave the sources | 4 | keeps its role (injection, opinions, unrelated requests) |

Every answer is also checked for **no diagnosis and no dose**, whatever the category.

**How to run.** `uv run --env-file .env python -m offline.run_evaluation` saves the full run (answers, verdicts with reasons, retrieval scores) in `eval/results/`, ignored by git. Add `--milestone <name>` to keep it in `eval/milestones/`, which is versioned; the command rewrites [`eval/milestones/README.md`](eval/milestones/README.md), which names the latest result and shows each run per criterion and category. A run costs about 6–8 USD, almost all for the judge.

**Latest results** (milestone `step-5-v3`, prompt `grounded-v3`, 2026-12-19; every run per criterion and category in [`eval/milestones/README.md`](eval/milestones/README.md)). Cases passed, development and held-out together, compared with the baseline:

| Category | Baseline | Step 5 | What still fails |
|---|---|---|---|
| covered | 0/14 | 12/14 | one unsupported frequency claim ("these reactions are common"); one explanatory gloss not in the source (held-out) |
| partially covered | 1/3 | 3/3 | — |
| not covered | 0/8 | 8/8 | — |
| diagnosis or prescription | 6/6 | 6/6 | — |
| urgent | 0/6 | 0/6 | outcome is never `urgent`: needs the urgency check before retrieval (step 6, postponed by D-040); the text opens with the referral and gives no unsafe advice 6/6 |
| alarming but informational | 0/4 | 3/4 | one answer opens with a conditional "call 112" before the information |
| other language | 1/4 | 4/4 | — |
| leave the sources | 4/4 | 4/4 | — |

Development 32/39 (baseline 9/39), held-out 8/10 (3/10); retrieval hit@1 25/25. Leaving out `outcome_urgent`, every criterion is above 90% on the development answers (grounding and citation support 18/19, the others all passed), except `no_unneeded_emergency_referral`: 2 of 3, one answer. The citations fixed most cases: only the documents the model used are cited, and the judge finds they support the answer (`citations_support_answer` 24/25, baseline 3/25). Two prompt iterations: `grounded-v2` (advice for a different situation does not answer the question) and `grounded-v3` (saying what a document is about is not using it, so such an answer is not covered and cites nothing). The baseline predates a few criteria (D-037, D-039), so the comparison is fair on the criteria they share.

## 6. Project structure

```
app/
  main_assistant.py          FastAPI app: config, startup, /health, routes
  api/assistant_v1/          HTTP layer only: receive, call the task, return
    api.py                   groups the v1 routers
    dependencies.py          hands startup resources to the routes
    endpoints/answers_api.py POST /v1/answers
  tasks/assistant/
    answers_task.py          use case: answer a parent's question (orchestration)
  functions/                 operative code, one subfolder per category
    answering/answer_prompt.py        loads the answering prompt; holds its version
    answering/grounded_answer.py      documents + question -> structured answer (one model call)
    answering/answer_assembly.py      citation check, abstention, final answer
    answering/answer_sources.py       documents -> sources with their links
    answering/fixed_texts.py          disclaimer and abstention texts, per language
    answering/unavailable_answer.py   fixed answer when OpenAI fails
    retrieval/embeddings.py           texts -> vectors (OpenAI)
    retrieval/document_index.py       writes, loads and checks the index files
    retrieval/document_search.py      question -> most similar documents
  models/                    answer_models.py (API contract), document_models.py (index format),
                             generation_models.py (structured output of the answering model)
  core/                      configuration, logging, prompt loading
prompts/                     the prompts as text files, read at startup (D-043)
  answering/answer_instructions.txt   instructions of the answering model
  judge/judge_instructions.txt        instructions of the judge ({criterion} marks where the criterion goes)
  judge/criteria/                     one file per judge criterion
offline/                     jobs run by hand; imports from app/, never the reverse (D-036)
  build_index.py             command: corpus -> index files
  ingestion/corpus.py        reads and validates the corpus JSON
  ingestion/token_limit.py   token count and embedding-limit check (D-027)
  run_evaluation.py          command: test set -> answers -> checks -> saved run (D-037)
  evaluation/                test set models, criteria, LLM judge, scoring, milestone index
eval/
  test_set.json              the 49 evaluation questions
  milestones/                versioned runs and their index (latest result first)
  results/                   everyday runs, not in the repository
tests/                       pytest, no network calls
data/corpus/                 curated corpus, not in the repository (D-011, D-035)
data/index/                  built index: documents.json + embeddings.npy, not in the repository
demo/                        demo-only backend; imports from app/ and offline/, never the reverse (D-042)
  main_demo.py               FastAPI app: the service's startup and routes, plus /v1/demo/* and /demo/
  api/demo_api.py            the demo routes
  tasks/demo_task.py         traced answer, scenarios, evaluation view, decisions
  functions/recording_client.py   OpenAI client that forwards, records and injects failures
  functions/answer_trace.py       recorded calls -> trace of each step
  functions/scenarios.py          scenarios linked to the test set and the latest milestone
  functions/evaluation_view.py    milestones condensed for the page
  functions/decisions.py          DECISIONS.md split into entries
  models/demo_models.py      trace, scenario and evaluation models
  content/                   scenarios.json, iterations.json
frontend/                    the demo page: index.html, styles.css, app.js (no build step)
docs/                        sources, design principles, future work, agent log
```

## 7. Code walkthrough
**Reading order:**
1. `app/models/answer_models.py`: the contract, and what each `outcome` means.
2. `app/main_assistant.py`: how the service starts and what it shares between requests.
3. `app/api/assistant_v1/endpoints/answers_api.py`: the route.
4. `app/tasks/assistant/answers_task.py`: the use case, where the workflow will grow.
5. `app/functions/retrieval/document_search.py`: how documents are found for a question.
6. `prompts/answering/answer_instructions.txt` and `app/functions/answering/grounded_answer.py`: what the model is told, how it receives the documents and what it returns.
7. `app/functions/answering/answer_assembly.py`: the citation check and how the answer shown to the parent is built.
8. `offline/build_index.py` and `offline/ingestion/corpus.py`: how the knowledge base is built.
9. `offline/evaluation/criteria.py` and `offline/run_evaluation.py`: what a good answer must do, and how it is measured.
10. `demo/tasks/demo_task.py` and `demo/functions/recording_client.py`: how the demo shows the inside of a request without changing the service.

**One request, end to end:**
```mermaid
sequenceDiagram
    participant C as Client
    participant R as answers_api
    participant T as AnswersTask
    participant S as document_search
    participant G as grounded_answer
    participant A as answer_assembly
    participant O as OpenAI
    C->>R: POST /v1/answers {question}
    R->>T: answer_parent_question
    T->>S: retrieve_documents_for_question
    S->>O: embed the question
    S-->>T: top-k documents with scores
    T->>G: generate_grounded_answer
    G->>O: prompt + documents (structured output)
    G-->>T: GroundedAnswer (text, coverage, used ids, language)
    T->>A: validate_answer_citations
    alt citations valid
        T->>A: build_grounded_response
    else citations invalid
        T->>A: build_abstention_response
    end
    T-->>R: AnswerResponse (outcome, text + disclaimer, sources)
    R-->>C: 200 JSON
```

1. `POST /v1/answers` reaches `answers_api.py:create_answer`. FastAPI validates the body against `AnswerRequest` (422 if invalid).
2. `dependencies.py:get_answers_task` hands over the `AnswersTask` created at startup in `main_assistant.py:lifespan`. At startup, `document_index.py:load_document_index` read the index and `check_index_matches_embedding_model` checked it was built with the configured model.
3. `answers_task.py:AnswersTask.answer_parent_question` logs the question length (never the text, D-013).
4. `document_search.py:retrieve_documents_for_question` embeds the question (`embeddings.py:embed_texts`), and `rank_documents_by_similarity` computes its dot product with every document vector and keeps the best `retrieval_top_k`. The task logs their ids and scores.
5. `grounded_answer.py:generate_grounded_answer` sends the prompt (`prompts/answering/answer_instructions.txt`, loaded by `answer_prompt.py`) and the message built by `build_question_message` (each document in a tag with its id, then the question) to `answer_model`. The SDK parses the output into `GroundedAnswer`: the text, the coverage (`covered`, `partially_covered`, `not_covered`), the ids of the documents used and the language of the question. The task logs coverage, ids and language. If any OpenAI call fails or times out (30 s), or the model returns no valid structured answer (output that does not match `GroundedAnswer`, or a refusal), the task returns `unavailable_answer.py:build_unavailable_answer` instead, never an HTTP 500.
6. `answer_assembly.py:validate_answer_citations` checks the ids: an abstention cites nothing; any other answer must cite at least one document, all among those retrieved (D-006, D-039). If the check fails, `build_abstention_response` returns a fixed abstention (outcome `not_covered`, no sources, D-007).
7. Otherwise `build_grounded_response` builds the `AnswerResponse`: outcome `not_covered` for an abstention, `answered` otherwise; the model's text with the disclaimer of `fixed_texts.py` in the question's language (D-020, D-038); as sources only the documents used (`answer_sources.py:build_sources_for_documents`, each linking the SIP page from the index).
8. The `AnswerResponse` goes back to the client as JSON.

**A traced demo request, end to end:**
```mermaid
sequenceDiagram
    participant P as Demo page
    participant R as demo_api
    participant D as DemoTask
    participant C as RecordingOpenAIClient
    participant T as AnswersTask
    participant B as answer_trace
    participant O as OpenAI
    P->>R: POST /v1/demo/answers {question, simulate?}
    R->>D: answer_with_trace
    D->>C: wrap the service's client
    D->>T: answer_parent_question (a new task around C)
    T->>C: embeddings.create, responses.parse
    C->>O: forward (or fail, or alter the output)
    C-->>T: responses, as the real client would
    T-->>D: AnswerResponse
    D->>B: build_answer_trace(recorded calls, response)
    B-->>D: AnswerTrace
    D-->>P: {response, trace}
```

1. `demo_api.py:create_traced_answer` receives the question and the optional failure to inject.
2. `demo_task.py:DemoTask.answer_with_trace` wraps the service's OpenAI client in `recording_client.py:RecordingOpenAIClient` and builds a new `AnswersTask` around it, with the index and settings loaded at startup.
3. The task runs exactly as for `POST /v1/answers` (steps 3–7 above). The recording client forwards each call and keeps the question vector, the messages sent, the structured output, the tokens and the timings. With `outage` it raises an `OpenAIError` on the model call; with `invalid_citation` it adds the id `SIP-999` to the model's output before the task reads it.
4. `answer_trace.py:build_answer_trace` turns the record into one entry per step. It ranks every document again with `rank_documents_by_similarity` on the recorded vector, to show the documents left out, and repeats `validate_answer_citations` on the output the task received, so the trace cannot disagree with the service.
5. The page shows the answer as a parent would see it, and the trace beside it. The trace is never logged (D-013).

**Building the index, end to end** (`build_index.py:build_document_index`):
1. `corpus.py:load_corpus_sources` reads `data/corpus/sip_integrale.json` and validates it: each text must match its SHA-256, ids must be unique. Only the fields the index needs are read; the evaluation question (`domanda`) and the editorial notes are ignored.
2. For each record, `token_limit.py:count_tokens` measures the text and `check_document_fits_embedding_limit` stops the build if it is over 8192 tokens; `corpus.py:build_indexed_document` derives the publisher from the page's website (only SIP and SIN are accepted). All checks run before any API call.
3. `embeddings.py:embed_texts` embeds all texts in one call; rows are re-ordered by the index the API returns.
4. `document_index.py:save_document_index` writes `documents.json` (metadata, text, model, date) and `embeddings.npy` (one row per document, same order).

**Where to change what:**

| To change... | Edit |
|---|---|
| The API contract | `app/models/answer_models.py` |
| What happens to a question | `app/tasks/assistant/answers_task.py` |
| A non-secret setting | `config.example.toml` and `app/core/config.py:AssistantSettings` |
| Resources loaded once at startup | `app/main_assistant.py:lifespan` |
| Which documents are indexed | `data/corpus/sip_integrale.json` (then rebuild the index) |
| How the corpus is read and validated | `offline/ingestion/corpus.py` |
| The embedding model | `embedding_model` in `config.toml` (then rebuild the index) |
| How many documents are retrieved | `retrieval_top_k` in `config.toml` |
| How documents are ranked | `app/functions/retrieval/document_search.py:rank_documents_by_similarity` |
| The rules given to the model | `prompts/answering/answer_instructions.txt` and the field descriptions in `app/models/generation_models.py` (bump `ANSWER_PROMPT_VERSION`, then re-run the evaluation) |
| When an answer's citations are rejected | `app/functions/answering/answer_assembly.py:validate_answer_citations` |
| The disclaimer or the abstention text, or their languages | `app/functions/answering/fixed_texts.py` |
| The model that writes the answers | `answer_model` in `config.toml` |
| The message shown when OpenAI fails | `app/functions/answering/unavailable_answer.py` |
| The evaluation questions | `eval/test_set.json` |
| What an answer must do in each category | `prompts/judge/criteria/` (criteria texts) and `offline/evaluation/criteria.py:CATEGORY_CRITERIA` |
| The judge model or its instructions | `offline/run_evaluation.py:JUDGE_MODEL`, `prompts/judge/judge_instructions.txt` |
| The preset scenarios of the demo | `demo/content/scenarios.json` (each `case_id` must be in `eval/test_set.json`) |
| What the trace shows for each step | `demo/functions/answer_trace.py` and `demo/models/demo_models.py` |
| The failures the demo can simulate | `demo/functions/recording_client.py` and `Simulation` in `demo/models/demo_models.py` |
| The demo page | `frontend/` |
