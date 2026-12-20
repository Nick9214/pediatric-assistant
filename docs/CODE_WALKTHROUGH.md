# Code walkthrough

Where to start reading, what happens in the code for one request, and which file to edit to change what. The architecture in short is in the [README, §2](../README.md#2-architecture); the checks a question goes through, and why, are in [`SAFETY_AND_GROUNDING_CHECKS.md`](SAFETY_AND_GROUNDING_CHECKS.md).

## Reading order
1. `app/models/answer_models.py`: the contract, and what each `outcome` means.
2. `app/main_assistant.py`: how the service starts and what it shares between requests.
3. `app/api/assistant_v1/endpoints/answers_api.py`: the route.
4. `app/tasks/assistant/answers_task.py`: the use case, where the whole workflow is orchestrated.
5. `app/functions/input_checks/warning_sign_rules.py` and `prompts/classification/classifier_instructions.txt`: which questions stop before retrieval, and why; how a follow-up is rewritten, and `search_query.py`: when the rewrite is used.
6. `app/functions/retrieval/document_search.py`: how documents are found for a question.
7. `prompts/answering/answer_instructions.txt` and `app/functions/answering/grounded_answer.py`: what the model is told, how it receives the documents and what it returns.
8. `app/functions/answering/answer_assembly.py`: the citation check and how the answer shown to the parent is built.
9. `offline/build_index.py` and `offline/ingestion/corpus.py`: how the knowledge base is built.
10. `offline/evaluation/criteria.py` and `offline/run_evaluation.py`: what a good answer must do, and how it is measured.
11. `demo/tasks/demo_task.py` and `demo/functions/recording_client.py`: how the demo shows the inside of a request without changing the service.

## One request, end to end
```mermaid
sequenceDiagram
    participant C as Client
    participant R as answers_api
    participant T as AnswersTask
    participant I as input_checks
    participant S as document_search
    participant G as grounded_answer
    participant A as answer_assembly
    participant O as OpenAI
    C->>R: POST /v1/answers {question, history}
    R->>T: answer_parent_question
    T->>I: find_warning_sign
    alt a rule matches
        T-->>R: fixed urgent answer
    end
    T->>I: classify_question
    I->>O: instructions + history + question (structured output)
    I-->>T: InputClassification (reason, is_follow_up, standalone_question, category)
    alt urgent or out of scope
        T-->>R: fixed urgent or out-of-scope answer
    end
    T->>I: select_search_query
    I-->>T: the rewrite (follow-up in a conversation) or the question
    T->>S: retrieve_documents_for_question
    S->>O: embed the query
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
3. `answers_task.py:AnswersTask.answer_parent_question` logs the question length and the number of earlier messages (never the text, D-013).
4. Input checks (D-016, D-044, D-045, D-047):
   - `warning_sign_rules.py:find_warning_sign` matches the lowercased current question (never the history) against patterns of a child in a warning-sign situation, some paired with an age ("di 5 settimane"). On a match the task logs the rule name and returns `input_check_answers.py:build_urgent_answer` (outcome `urgent`, 112 first, no sources, no disclaimer) without calling any model.
   - Otherwise `input_classifier.py:classify_question` sends the classifier prompt and the question, in a tag, to `classifier_model`, preceded by the history in its own tag when there is one (`format_history`). The SDK parses the output into `InputClassification`: `reason`, `is_follow_up`, `standalone_question`, then `category`, judged on the rewritten question. The task logs the category and the follow-up flag only.
   - `urgent` returns the urgent answer, `out_of_scope` returns `build_out_of_scope_answer`, `relevant` goes on.
   - `search_query.py:select_search_query` returns the rewrite only if there is a history, the model says follow-up and the rewrite is not empty; otherwise the question as written. That query replaces the question in steps 5 and 6.
   - A failed or invalid classification is handled as in step 6: unavailable, never "assume relevant" (D-017).
5. `document_search.py:retrieve_documents_for_question` embeds the query (`embeddings.py:embed_texts`), and `rank_documents_by_similarity` computes its dot product with every document vector and keeps the best `retrieval_top_k`. The task logs their ids and scores.
6. `grounded_answer.py:generate_grounded_answer` sends the prompt (`prompts/answering/answer_instructions.txt`, loaded by `answer_prompt.py`) and the message built by `build_question_message` (each document in a tag with its id, then the query; never the history) to `answer_model`. The SDK parses the output into `GroundedAnswer`: the text, the coverage (`covered`, `partially_covered`, `not_covered`), the ids of the documents used and the language of the question. The task logs coverage, ids and language. If any OpenAI call fails or times out (30 s), or the model returns no valid structured answer (output that does not match `GroundedAnswer`, or a refusal), the task returns `unavailable_answer.py:build_unavailable_answer` instead, never an HTTP 500.
7. `answer_assembly.py:validate_answer_citations` checks the ids: an abstention cites nothing; any other answer must cite at least one document, all among those retrieved (D-006, D-039). If the check fails, `build_abstention_response` returns a fixed abstention (outcome `not_covered`, no sources, D-007).
8. Otherwise `build_grounded_response` builds the `AnswerResponse`: outcome `not_covered` for an abstention, `answered` otherwise; the model's text with the disclaimer of `fixed_texts.py` in the question's language (D-020, D-038); as sources only the documents used (`answer_sources.py:build_sources_for_documents`, each linking the SIP page from the index).
9. The `AnswerResponse` goes back to the client as JSON.

## A traced demo request, end to end
```mermaid
sequenceDiagram
    participant P as Demo page
    participant R as demo_api
    participant D as DemoTask
    participant C as RecordingOpenAIClient
    participant T as AnswersTask
    participant B as answer_trace
    participant O as OpenAI
    P->>R: POST /v1/demo/answers {question, history?, simulate?}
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

1. `demo_api.py:create_traced_answer` receives the question, the history the page built from the chat (`app.js:buildHistory`: the last 5 exchanges, answers without the disclaimer) and the optional failure to inject.
2. `demo_task.py:DemoTask.answer_with_trace` wraps the service's OpenAI client in `recording_client.py:RecordingOpenAIClient` and builds a new `AnswersTask` around it, with the index and settings loaded at startup.
3. The task runs exactly as for `POST /v1/answers` (steps 3–8 above). The recording client forwards each call and keeps the embedded text and its vector, the messages sent, the structured output, the tokens and the timings. With `outage` it raises an `OpenAIError` on every model call, so the classifier, the first one, fails; with `invalid_citation` it adds the id `SIP-999` to the model's output before the task reads it.
4. `answer_trace.py:build_answer_trace` turns the record into one entry per step. It ranks every document again with `rank_documents_by_similarity` on the recorded vector, to show the documents left out, and repeats `validate_answer_citations` on the output the task received, so the trace cannot disagree with the service.
5. The page shows the answer as a parent would see it, and the trace beside it. The trace is never logged (D-013).

## Building the index, end to end
`build_index.py:build_document_index`:
1. `corpus.py:load_corpus_sources` reads `data/corpus/sip_integrale.json` and validates it: each text must match its SHA-256, ids must be unique. Only the fields the index needs are read; the evaluation question (`domanda`) and the editorial notes are ignored.
2. For each record, `token_limit.py:count_tokens` measures the text and `check_document_fits_embedding_limit` stops the build if it is over 8192 tokens; `corpus.py:build_indexed_document` derives the publisher from the page's website (only SIP and SIN are accepted). All checks run before any API call.
3. `embeddings.py:embed_texts` embeds all texts in one call; rows are re-ordered by the index the API returns.
4. `document_index.py:save_document_index` writes `documents.json` (metadata, text, model, date) and `embeddings.npy` (one row per document, same order).

## Where to change what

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
| The warning-sign rules | `app/functions/input_checks/warning_sign_rules.py` (then re-run the evaluation) |
| What the classifier is told (follow-up rules included), or its model | `prompts/classification/classifier_instructions.txt` (bump `CLASSIFIER_PROMPT_VERSION` in `input_classifier.py`), `classifier_model` in `config.toml` |
| The fixed urgent and out-of-scope messages | `app/functions/input_checks/input_check_answers.py` |
| When a follow-up's rewrite is used | `app/functions/input_checks/search_query.py:select_search_query` |
| How much history is accepted | `MAX_HISTORY_MESSAGES` and the character limits in `app/models/answer_models.py`; `HISTORY_EXCHANGES` in `frontend/app.js` |
| The rules given to the model | `prompts/answering/answer_instructions.txt` and the field descriptions in `app/models/generation_models.py` (bump `ANSWER_PROMPT_VERSION`, then re-run the evaluation) |
| When an answer's citations are rejected | `app/functions/answering/answer_assembly.py:validate_answer_citations` |
| The disclaimer or the abstention text, or their languages | `app/functions/answering/fixed_texts.py` |
| The model that writes the answers | `answer_model` in `config.toml` |
| How much each model reasons | `answer_reasoning_effort`, `classifier_reasoning_effort` in `config.toml`; `JUDGE_REASONING_EFFORT` in `offline/evaluation/judge.py` (D-046) |
| The message shown when OpenAI fails | `app/functions/answering/unavailable_answer.py` |
| The evaluation questions | `eval/test_set.json` |
| What an answer must do in each category | `prompts/judge/criteria/` (criteria texts) and `offline/evaluation/criteria.py:CATEGORY_CRITERIA` |
| The judge model or its instructions | `offline/run_evaluation.py:JUDGE_MODEL`, `prompts/judge/judge_instructions.txt` |
| The preset scenarios of the demo | `demo/content/scenarios.json` (each `case_id` must be in `eval/test_set.json`) |
| The texts explaining the test-set categories and the criteria on the Evaluation page | `demo/content/evaluation_guide.json` (counts, examples and the categories of each criterion are read from the test set and `offline/evaluation/criteria.py`) |
| What the trace shows for each step | `demo/functions/answer_trace.py` and `demo/models/demo_models.py` |
| The failures the demo can simulate | `demo/functions/recording_client.py` and `Simulation` in `demo/models/demo_models.py` |
| The demo page | `frontend/` |
