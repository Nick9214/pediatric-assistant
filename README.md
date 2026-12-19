# PALM pediatric assistant

Prototype of a conversational assistant that answers parents' questions about their children's health using **only** public content from the Società Italiana di Neonatologia (SIN) and the Società Italiana di Pediatria (SIP).

> **Status:** step 3 of the build plan (D-029): the naive RAG baseline. The service retrieves the documents closest to each question and a model answers from them with one call. The rules (sources only, no diagnosis, no doses, urgent cases to 112) are only in the prompt: no code checks the answer yet, every retrieved document is cited, and the outcome is always `answered` unless OpenAI fails. The checks come in steps 5–7. Design choices are in [`DECISIONS.md`](DECISIONS.md).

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

The knowledge base is built offline by a command, not by the service (D-003):

```mermaid
flowchart LR
    list[data/documents.toml] --> cmd[build_index]
    pdfs[data/raw/*.pdf] --> cmd
    cmd -->|one embeddings call| openai[OpenAI]
    cmd --> index[data/index/<br/>documents.json + embeddings.npy]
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

A blank question or one longer than 1000 characters returns HTTP 422. The interactive documentation is at `http://localhost:8000/docs` while the service runs.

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

Then put your OpenAI key in `.env`. The source PDFs are not in the repository for now (D-011): download the ones listed in `data/documents.toml` into `data/raw/`, with the file names given there. Build the index (reads `data/documents.toml` and the PDFs in `data/raw/`):

```powershell
uv run --env-file .env python -m app.commands.build_index
```

Start the service. It loads the index at startup and stops with a clear message if the index is missing, was built with another embedding model, or the OpenAI key is missing:

```powershell
uv run --env-file .env uvicorn app.main_assistant:app --port 8000
```

```powershell
uv run pytest
```

| Variable | Where | Needed from |
|---|---|---|
| `OPENAI_API_KEY` | `.env` (copy `.env.example`) | step 1 |
| `ASSISTANT_CONFIG_PATH` | environment, optional | — (defaults to `config.toml`) |

Settings in `config.toml`: `log_level`, `embedding_model`, `answer_model`, `index_dir` (default `data/index`) and `retrieval_top_k` (default 3).

## 5. Evaluation
*To be written in step 4.*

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
    answering/baseline_prompt.py      the baseline prompt and its version
    answering/baseline_answer.py      documents + question -> answer text (one model call)
    answering/answer_sources.py       documents -> sources with their links
    answering/unavailable_answer.py   fixed answer when OpenAI fails
    ingestion/document_list.py        reads data/documents.toml
    ingestion/pdf_text.py             PDF -> text, minimal cleaning
    ingestion/token_limit.py          token count and embedding-limit check (D-027)
    retrieval/embeddings.py           texts -> vectors (OpenAI)
    retrieval/document_index.py       writes, loads and checks the index files
    retrieval/document_search.py      question -> most similar documents
  commands/build_index.py    offline ingestion command
  models/                    answer_models.py (API contract), document_models.py (knowledge base)
  core/                      configuration and logging
tests/                       pytest, no network calls
data/documents.toml          hand-written document list (D-027, D-032)
data/raw/                    source PDFs
data/index/                  built index: documents.json + embeddings.npy
docs/                        sources, design principles, future work, agent log
```

## 7. Code walkthrough
**Reading order:**
1. `app/models/answer_models.py`: the contract, and what each `outcome` means.
2. `app/main_assistant.py`: how the service starts and what it shares between requests.
3. `app/api/assistant_v1/endpoints/answers_api.py`: the route.
4. `app/tasks/assistant/answers_task.py`: the use case, where the workflow will grow.
5. `app/functions/retrieval/document_search.py`: how documents are found for a question.
6. `app/functions/answering/baseline_prompt.py` and `baseline_answer.py`: what the model is told and how it receives the documents.
7. `app/commands/build_index.py`: how the knowledge base is built.

**One request, end to end:**
1. `POST /v1/answers` reaches `answers_api.py:create_answer`. FastAPI validates the body against `AnswerRequest` (422 if invalid).
2. `dependencies.py:get_answers_task` hands over the `AnswersTask` created at startup in `main_assistant.py:lifespan`. At startup, `document_index.py:load_document_index` read the index and `check_index_matches_embedding_model` checked it was built with the configured model.
3. `answers_task.py:AnswersTask.answer_parent_question` logs the question length (never the text, D-013).
4. `document_search.py:retrieve_documents_for_question` embeds the question (`embeddings.py:embed_texts`), and `rank_documents_by_similarity` computes its dot product with every document vector and keeps the best `retrieval_top_k`. The task logs their ids and scores.
5. `baseline_answer.py:generate_baseline_answer` sends the prompt of `baseline_prompt.py` and the message built by `build_question_message` (each document in a tag with its id, then the question) to `answer_model`, and returns the text.
6. The task builds the `AnswerResponse`: outcome `answered`, the model's text, and every retrieved document as a source (`answer_sources.py:build_sources_for_documents`, links from the document list). If any OpenAI call fails or times out (30 s), it returns `unavailable_answer.py:build_unavailable_answer` instead.
7. The `AnswerResponse` goes back to the client as JSON.

**Building the index, end to end** (`build_index.py:build_document_index`):
1. `document_list.py:load_document_list` reads and validates `data/documents.toml` (unique ids, at least one link per document).
2. For each document, `pdf_text.py:extract_text_from_pdf` extracts the text, `token_limit.py:count_tokens` measures it and `check_document_fits_embedding_limit` stops the build if it is over 8192 tokens. All checks run before any API call.
3. `embeddings.py:embed_texts` embeds all texts in one call; rows are re-ordered by the index the API returns.
4. `document_index.py:save_document_index` writes `documents.json` (metadata, text, model, date) and `embeddings.npy` (one row per document, same order).

**Where to change what:**

| To change... | Edit |
|---|---|
| The API contract | `app/models/answer_models.py` |
| What happens to a question | `app/tasks/assistant/answers_task.py` |
| A non-secret setting | `config.example.toml` and `app/core/config.py:AssistantSettings` |
| Resources loaded once at startup | `app/main_assistant.py:lifespan` |
| Which documents are indexed | `data/documents.toml` (then rebuild the index) |
| How PDF text is cleaned | `app/functions/ingestion/pdf_text.py:clean_extracted_text` |
| The embedding model | `embedding_model` in `config.toml` (then rebuild the index) |
| How many documents are retrieved | `retrieval_top_k` in `config.toml` |
| How documents are ranked | `app/functions/retrieval/document_search.py:rank_documents_by_similarity` |
| The rules given to the model | `app/functions/answering/baseline_prompt.py` (bump `BASELINE_PROMPT_VERSION`, then re-run the evaluation) |
| The model that writes the answers | `answer_model` in `config.toml` |
| The message shown when OpenAI fails | `app/functions/answering/unavailable_answer.py` |
