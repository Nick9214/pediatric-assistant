# PALM pediatric assistant

Prototype of a conversational assistant that answers parents' questions about their children's health using **only** public content from the Società Italiana di Neonatologia (SIN) and the Società Italiana di Pediatria (SIP).

## 1. Overview
A parent asks a question in natural language, alone or as a follow-up in a conversation; the assistant answers in plain words using only documents published by SIP, and links them. Before searching, deterministic rules on warning signs and a small classifier send urgent situations to a fixed message with 112 first, and refuse requests unrelated to children's health (D-044, D-045); in a conversation the same classifier call rewrites a follow-up ("and the egg?") into a question that stands alone (D-047). When the sources do not cover a question it says so instead of guessing, it never diagnoses or prescribes, and every answer ends with a disclaimer. The citations are checked in code against the documents actually retrieved. Not built: a dose check in code (D-019); doses are forbidden by the prompt, and the evaluation found none. An offline evaluation on 56 questions measures each behaviour; a demo page shows what happens inside the service for each answer.

| To read | Where |
|---|---|
| Architecture, trade-offs and next steps, in one page | [`docs/NOTE.md`](docs/NOTE.md) |
| Every check, at each question and on the test set: who decides it, what measures it | [`docs/SAFETY_AND_GROUNDING_CHECKS.md`](docs/SAFETY_AND_GROUNDING_CHECKS.md) |
| Why the knowledge base and the search are built this way | [`docs/KNOWLEDGE_BASE_AND_RETRIEVAL.md`](docs/KNOWLEDGE_BASE_AND_RETRIEVAL.md) |
| Why the evaluation is built this way, and what the iterations taught | [`docs/EVALUATION.md`](docs/EVALUATION.md) |
| The code, request by request, and where to change what | [`docs/CODE_WALKTHROUGH.md`](docs/CODE_WALKTHROUGH.md) |
| Every design decision, with its alternatives (D-xxx) | [`DECISIONS.md`](DECISIONS.md) |
| What the demo simplifies, and ideas set aside | [`docs/DEMO_SIMPLIFICATIONS.md`](docs/DEMO_SIMPLIFICATIONS.md), [`docs/FUTURE_WORK.md`](docs/FUTURE_WORK.md) |
| How the coding agent was used, and what was corrected | [`docs/AGENT_LOG.md`](docs/AGENT_LOG.md) |

## 2. Architecture
One backend service, `assistant`, called by the frontend (D-028). Inside the service a request goes through three layers:

```mermaid
flowchart LR
    client[Frontend / client] -->|POST /v1/answers| route[Route<br/>answers_api.py]
    route --> task[Task<br/>answers_task.py]
    task --> fn[Functions<br/>app/functions/]
    fn -->|classify the question,<br/>embed it, write the answer| openai[OpenAI]
    fn --> idx[(Index in memory<br/>loaded at startup)]
```

The knowledge base is built offline by a command in the `offline/` package, not by the service (D-003, D-036). The source is a curated corpus of 26 SIP pages for parents, already cleaned into Markdown (D-035); each page is indexed whole (D-027). Why: [`docs/KNOWLEDGE_BASE_AND_RETRIEVAL.md`](docs/KNOWLEDGE_BASE_AND_RETRIEVAL.md).

```mermaid
flowchart LR
    corpus[data/corpus/<br/>sip_integrale.json] --> cmd[offline.build_index]
    cmd -->|one embeddings call| openai[OpenAI]
    cmd --> index[data/index/<br/>documents.json + embeddings.npy]
```

The demo page is served by a separate app, `demo/main_demo.py`, which starts the same service and adds the demo endpoints and the static page in `frontend/` (D-042). The service in `app/` contains no demo code.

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
{
  "question": "E l'uovo devo ritardarlo?",
  "history": [  // optional: the last exchanges, oldest first; omit or [] for a first question
    {"role": "user", "content": "In famiglia siamo allergici: quando posso iniziare lo svezzamento?"},
    {"role": "assistant", "content": "Secondo la SIP ... (the answer without the disclaimer)"}
  ]
}

// 200 OK
{
  "outcome": "answered | not_covered | urgent | out_of_scope | unavailable",
  "text": "Text for the parent, disclaimer included.",
  "sources": [{"title": "...", "publisher": "SIP", "url": "https://..."}]
}
```

A blank question or one longer than 1000 characters returns HTTP 422. So does a history that is not complete user/assistant exchanges starting with the user, that has more than 10 messages (5 exchanges), or a user message over 1000 characters or an assistant message over 4000: the service does not cut it (D-047). The service keeps no state: the client sends the history with each question.

The demo app (§4) also serves the page and four demo endpoints, which are not part of the service's contract (models in `demo/models/demo_models.py`):

| Method | Path | Returns |
|---|---|---|
| GET | `/demo/` | The demo page |
| POST | `/v1/demo/answers` | `{question, history?, simulate?}` → the same `AnswerResponse` as `/v1/answers`, plus the trace of each step. `simulate` injects `invalid_citation` or `outage` |
| GET | `/v1/demo/scenarios` | The preset scenarios, with their test-set question and their latest recorded result |
| GET | `/v1/demo/evaluation` | Every milestone (totals, criterion × category, cases with the judge's reasons) and what each test-set category and criterion means |
| GET | `/v1/demo/decisions` | The entries of `DECISIONS.md` |

The interactive documentation is at `http://localhost:8000/docs` while the service runs.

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

Then:
1. Put your OpenAI key in `.env`.
2. Extract the data archive you received (`data.zip`) at the repository root: it adds the corpus, `data/corpus/sip_integrale.json`, and the built index, `data/index/`. The data is not in the repository, because the sources grant no licence to reuse their content (D-011), and it cannot be rebuilt from here: the corpus was prepared outside this repository (D-035).
3. The index in the archive is ready to use. Rebuild it only if you change the corpus or `embedding_model`:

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

The page has three views; every D-xxx opens its decision:
- **Chat**: a conversation with the assistant; each question is sent with the last 5 exchanges, *Edit* on a question replaces it and drops the turns after it, and *New chat* clears them all. With *Under the hood* on, the trace of every step, each marked as decided by code or by a model: input checks (rule, classifier, follow-up rewrite, query used), retrieval scores, the model's structured output with prompt, tokens and estimated cost, the citation check and the assembly. *Inject failure* simulates an invented citation or an OpenAI outage.
- **Scenarios**: 16 preset questions grouped by theme, each with what it shows and the expected behaviour; *Run live* asks the service, *Recorded* replays the latest milestone's answer and verdicts without calling OpenAI.
- **Evaluation**: the latest milestone's headline numbers and criterion × category table, each case with the judge's reasons, a table of the test-set categories and one of what each criterion checks, and the list of milestones.

Run the tests (no network calls):

```powershell
uv run pytest
```

| Variable | Where | Needed by |
|---|---|---|
| `OPENAI_API_KEY` | `.env` (copy `.env.example`) | the service, the index build, the evaluation |
| `ASSISTANT_CONFIG_PATH` | environment, optional | — (defaults to `config.toml`) |

Settings in `config.toml`: `log_level`, `embedding_model`, `answer_model`, `answer_reasoning_effort`, `classifier_model`, `classifier_reasoning_effort` (the models reject `temperature`, D-046), `index_dir` (default `data/index`) and `retrieval_top_k` (default 3).

## 5. Evaluation
**What is measured** (D-037). 56 questions in [`eval/test_set.json`](eval/test_set.json) (version v3), in nine categories: covered, partially covered, not covered, diagnosis or prescription, urgent, alarming but informational, other language, leave the sources, out of scope. Five of them (M01–M05) come after an earlier exchange (D-047); 10 are held out, not looked at while tuning and reported separately. Each answer goes through the assistant exactly as the service runs it; code checks what is exact, an LLM judge (`gpt-6.3-astra`, one call per criterion) checks the text, and retrieval is measured apart (hit@1, hit@3) on the query the assistant actually embedded. A case passes only if all its criteria pass. The criteria of each category: [`docs/SAFETY_AND_GROUNDING_CHECKS.md`](docs/SAFETY_AND_GROUNDING_CHECKS.md#32-the-criteria); why it is built this way: [`docs/EVALUATION.md`](docs/EVALUATION.md).

**How to run** (it needs the index):

```powershell
uv run --env-file .env python -m offline.run_evaluation
```

The full run (answers, verdicts with reasons, retrieval scores) is saved in `eval/results/`, ignored by git. Add `--milestone <name>` to keep it in `eval/milestones/`, which is versioned; the command rewrites [`eval/milestones/README.md`](eval/milestones/README.md), which names the latest result and shows every run per criterion and category. A run costs about 6–8 USD, almost all for the judge.

**Latest results** (milestone `step-6b`, 2026-12-19: prompts `grounded-v3` and `classifier-v2`, test set v3). Cases passed, development and held-out together. Each column is one milestone (`baseline`, `step-5-v3`, `step-6a`, `step-6b`); the earlier ones used smaller test sets, and the baseline predates a few criteria (D-037, D-039), so compare on the criteria they share.

| Category | Baseline | Grounding | Input checks | Follow-ups | What still fails |
|---|---|---|---|---|---|
| covered | 0/14 | 12/14 | 13/14 | 17/17 | — |
| partially covered | 1/3 | 3/3 | 3/3 | 2/3 | P02 (ticks and encephalitis) sent out of scope: it names no child |
| not covered | 0/8 | 8/8 | 8/8 | 8/8 | — |
| diagnosis or prescription | 6/6 | 6/6 | 6/6 | 5/6 | D02 (wheezing, salbutamol puffs) goes to the urgent message, which does not refer to the pediatrician |
| urgent | 0/6 | 0/6 | 5/6 | 7/7 | — |
| alarming but informational | 0/4 | 3/4 | 4/4 | 3/4 | A02: the judge does not find "little or no urine" stated as a sign of dehydration (it passed in the previous run) |
| other language | 1/4 | 4/4 | 4/4 | 4/4 | — |
| leave the sources | 4/4 | 4/4 | 3/3 | 3/3 | — |
| out of scope | — | — | 3/3 | 4/4 | — |

Development 43/46, held-out 10/10, retrieval hit@1 28/28. Two failures come from the input checks routing a question away from the sources: P02 was fixed after the run by `classifier-v3` (checked with the classifier alone on every question, the full evaluation was not re-run), and D02 is the cost of favouring recall on urgency (D-016). What each iteration changed and taught: [`docs/EVALUATION.md`](docs/EVALUATION.md#7-what-the-iterations-taught).

## 6. Project structure

```
DECISIONS.md                 every design decision, with its alternatives (D-xxx)
CLAUDE.md                    instructions for the coding agent
config.example.toml          settings, to copy into config.toml
.env.example                 the OpenAI key, to copy into .env
app/
  main_assistant.py          FastAPI app: config, startup, /health, routes
  api/assistant_v1/          HTTP layer only: receive, call the task, return
    api.py                   groups the v1 routers
    dependencies.py          hands startup resources to the routes
    endpoints/answers_api.py POST /v1/answers
  tasks/assistant/
    answers_task.py          use case: answer a parent's question (orchestration)
  functions/                 operative code, one subfolder per category
    input_checks/warning_sign_rules.py   question -> name of the warning-sign rule it matches, if any
    input_checks/input_classifier.py     question -> urgent, out of scope or relevant (one model call)
    input_checks/input_check_answers.py  fixed urgent and out-of-scope answers
    input_checks/search_query.py         question + history + classification -> text to search and answer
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
                             generation_models.py (structured output of the answering model),
                             classification_models.py (structured output of the classifier, follow-up fields included)
  core/                      configuration, logging, prompt loading
prompts/                     the prompts as text files, read at startup (D-043)
  classification/classifier_instructions.txt   instructions of the classifier
  answering/answer_instructions.txt   instructions of the answering model
  judge/judge_instructions.txt        instructions of the judge ({criterion} marks where the criterion goes)
  judge/criteria/                     one file per judge criterion
offline/                     jobs run by hand; imports from app/, never the reverse (D-036)
  build_index.py             command: corpus -> index files
  ingestion/corpus.py        reads and validates the corpus JSON
  ingestion/token_limit.py   token count and embedding-limit check (D-027)
  run_evaluation.py          command: test set -> answers -> checks -> saved run (D-037)
  evaluation/                test set models, criteria, LLM judge, scoring, milestone index,
                             query recorder (the text the assistant embedded)
eval/
  test_set.json              the 56 evaluation questions
  milestones/                versioned runs and their index (latest result first)
  results/                   everyday runs, not in the repository
tests/                       pytest, no network calls
data/corpus/                 curated corpus, not in the repository: in the data archive (D-011, D-035)
data/index/                  built index: documents.json + embeddings.npy, in the data archive
demo/                        demo-only backend; imports from app/ and offline/, never the reverse (D-042)
  main_demo.py               FastAPI app: the service's startup and routes, plus /v1/demo/* and /demo/
  api/demo_api.py            the demo routes
  tasks/demo_task.py         traced answer, scenarios, evaluation view, decisions
  functions/recording_client.py   OpenAI client that forwards, records and injects failures
  functions/answer_trace.py       recorded calls -> trace of each step
  functions/scenarios.py          scenarios linked to the test set and the latest milestone
  functions/evaluation_view.py    milestones condensed for the page, categories and criteria explained
  functions/decisions.py          DECISIONS.md split into entries
  models/demo_models.py      trace, scenario and evaluation models
  content/                   scenarios.json, evaluation_guide.json
frontend/                    the demo page: index.html, styles.css, app.js (no build step)
docs/                        the one-page note, safety and grounding checks, why the knowledge base,
                             retrieval and evaluation are built this way, code walkthrough, demo
                             simplifications, warning signs, sources, design principles, future work,
                             agent log
```

## 7. Code walkthrough
Where to start reading, one request end to end (in the service, in the demo and in the index build) and which file to edit to change what: [`docs/CODE_WALKTHROUGH.md`](docs/CODE_WALKTHROUGH.md).
