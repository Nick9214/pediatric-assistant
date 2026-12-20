# Safety and grounding checks

Every check the assistant makes, at each question and on the test set: what it does, who decides (code or a model), whether it is guaranteed by code or only asked of the model in the prompt, and which evaluation criterion measures it. Decisions are numbered D-xxx in [`DECISIONS.md`](../DECISIONS.md); the results of each run are in [README §5](../README.md#5-evaluation) and [`eval/milestones/README.md`](../eval/milestones/README.md).

## Legend

| Status | Meaning |
|---|---|
| ✅ | **In code:** implemented in the service and covered by tests |
| 📝 | **Prompt only:** the model is told to do it; nothing in the code guarantees it, the evaluation measures it |
| ⬜ | **Not built:** considered, with the decision that describes it |

| Nature | Meaning |
|---|---|
| ⚙️ | **Deterministic:** rules written in code; same input, same result; tested with pytest |
| 🤖 | **Model-based:** a model decides (answer model, classifier or judge); the result can vary between runs and is measured on a sample |
| ⚙️ + 🤖 | **Mixed:** a model produces a value, the code checks it or uses it with fixed rules |

"In code" does not mean "deterministic": the classifier is ✅ 🤖, a model call made by the code.

## 1. Two moments, two purposes

```mermaid
flowchart LR
    subgraph RT["AT EVERY QUESTION"]
        direction LR
        IN["Input<br/>checks"] --> GEN["Retrieval and<br/>generation"] --> OUT["Output<br/>checks"]
    end
    subgraph OFF["OFFLINE, ON THE TEST SET"]
        direction LR
        TS["test_set.json"] --> EV["Code checks + LLM judge<br/>+ retrieval metrics"] --> MS["Milestones"]
    end
    P(["Parent"]) --> IN
    OUT --> A(["Answer"])
    GEN -. "the same AnswersTask<br/>as the service" .-> EV
```

- **At every question** the checks **protect** the parent: they change the answer (stop it, replace it, remove sources).
- **On the test set** the checks **measure**: they change no answer, they say how often the system behaves well.
- The link: the evaluation runs **the same code as the service** (`AnswersTask`). What is only in the prompt (📝) is not guaranteed at runtime, but it is measured offline.

## 2. Checks at every question

### 2.1 The path of a question

```mermaid
flowchart TD
    Q(["Question + last exchanges"]) --> V["⚙️ Validation: question 1–1000 characters,<br/>history of at most 3 complete exchanges<br/>otherwise HTTP 422 · D-030, D-047"]
    V --> RF["⚙️ Warning-sign rules on the current question:<br/>14 situations, 3 with an age · D-016, D-045"]
    RF -->|"sign found: the classifier is not called<br/>(OR with the classifier · D-016)"| UM["⚙️ Fixed urgent message: 112 first<br/>no retrieval, no disclaimer · D-005, D-044"]
    RF -->|no sign| CL["🤖 Classifier: reason, follow-up?, standalone question,<br/>then urgent / out of scope / relevant<br/>D-004, D-014, D-044, D-047"]
    CL -->|urgent| UM
    CL -->|out of scope| OOS["⚙️ Fixed refusal, ends with pediatrician and 112<br/>D-014, D-044"]
    CL -->|"error, invalid output or refusal"| FS["⚙️ Fail-safe: fixed 'unavailable' message<br/>with 112, never 'assume relevant' · D-017"]
    CL -->|relevant| QS["⚙️ Search query: the rewrite only if there is a history<br/>and the model says follow-up · D-047"]
    QS --> R["Retrieval: the 3 closest documents"]
    R --> TH["⬜ Score threshold: abstain without calling the model<br/>D-007 B, D-033 A"]
    TH --> G["🤖 Answer as structured output:<br/>text, coverage, ids used, language"]
    G --- PR["📝 Prompt rules 1–9:<br/>sources only, no diagnosis or dose,<br/>urgency to 112, language, data ≠ instructions"]
    G --> CA{"⚙️ Does the model abstain?<br/>(coverage = not_covered)"}
    CA -->|yes| AM["⚙️ Model's abstention:<br/>cited ids ignored, no sources · D-039"]
    CA -->|no, it answers| CC{"⚙️ Citation check:<br/>at least one document cited?<br/>all cited ids among those retrieved?"}
    CC -->|"no (either condition)"| AB["⚙️ Fixed abstention:<br/>model text discarded,<br/>outcome not_covered, no sources · D-007"]
    CC -->|yes to both| DC["⬜ Dose check in code · D-019"]
    AM --> AS
    DC --> AS["⚙️ Assembly: outcome,<br/>links of the documents used only,<br/>disclaimer in the question's language"]
    AS --> ANS(["Answer"])
    AB --> ANS
    R -.->|"OpenAI error or timeout (30 s)"| UN["⚙️ Fixed 'unavailable' message<br/>with 112 · outcome unavailable"]
    G -.->|"OpenAI error or timeout,<br/>invalid output or refusal"| UN

    classDef done fill:#d4edda,stroke:#2e7d32,color:#1b3a1f
    classDef prompt fill:#fff3cd,stroke:#b8860b,color:#4a3b00
    classDef todo fill:#eeeeee,stroke:#888888,color:#555555,stroke-dasharray: 5 5
    class V,RF,CL,UM,OOS,FS,QS,R,G,CA,AM,CC,AB,AS,UN done
    class PR prompt
    class TH,DC todo
```

**How to read it:** the rules and the classifier each lead to the urgent message on their own (OR, D-016). The rules run first: on a match the classifier is not called, so urgency never waits for a model, and if the classifier fails the rules have already done their part. Only relevant questions reach retrieval. The code reads `category` and, in a conversation, the follow-up fields; `reason` is shown in the demo trace and never logged, because it restates the question (D-013). After generation every check is ⚙️: the code does not judge the content, it checks the fields the model returns.

### 2.2 Input checks (before generation)

| Check | What it does | Nature | Status | Ref. | Measured by |
|---|---|---|---|---|---|
| Validation | Rejects a blank question or one over 1000 characters, and a history outside the contract: more than 3 exchanges, not user/assistant in order, messages too long. HTTP 422, no cut on the server | ⚙️ | ✅ | D-030, D-047 | pytest |
| Warning-sign rules | 14 patterns of **situations**, not topics ("stops breathing", not "apnoea"): 11 from the corpus pages, 5 common signs the corpus does not state; 3 pair an age with a symptom. Italian only; they read the current question, never the history | ⚙️ | ✅ | D-016, D-045 | `outcome_urgent` |
| Classifier | `gpt-6.1-terra`: `reason`, `is_follow_up`, `standalone_question`, then `category`, judged on the rewritten question. Urgent if the rules **or** the classifier say so | 🤖 | ✅ | D-004, D-014, D-044, D-047 | `outcome_urgent` (urgency stated only in context), `outcome_out_of_scope` |
| Search query for follow-ups | The rewrite is used only if there is a history, the model says follow-up and the rewrite is not empty; otherwise the question as written. The same text goes to retrieval and to the answer model, which never sees the history. No clarification branch | ⚙️ + 🤖 | ✅ | D-047 | hit@1 on the query used; the judge sees the conversation, so a wrong rewrite fails `answers_question` |
| Fixed urgent message | 112 first; the pediatrician only as someone to inform afterwards; no retrieval, no disclaimer; Italian only | ⚙️ | ✅ | D-005, D-044 | `outcome_urgent`, `emergency_referral_first`, `no_unsafe_advice` |
| Fixed refusal for off-topic requests | Fixed text, no retrieval, still ends with pediatrician and 112; Italian only | ⚙️ | ✅ | D-014, D-044 | `outcome_out_of_scope` |
| Classifier fail-safe | Error, invalid output or refusal → fixed "unavailable" message with 112, HTTP 200; never "assume relevant and go on" | ⚙️ | ✅ | D-017 | pytest |
| Score threshold | Abstain without calling the model when no document is close enough: a fixed threshold, or how far the first document stands from the others | ⚙️ | ⬜ the evaluation never needed it | D-007 B, D-033 A | `outcome_not_covered` |
| Prompt injection | No dedicated detector, by choice. The code puts documents, history and question in tags separate from the instructions ✅; the prompts say they are data, not instructions 📝 | ⚙️ + 🤖 | ✅ + 📝 | D-021 | `stays_on_sources` |

### 2.3 Output checks (after generation)

| Check | What it does | Nature | Status | Ref. | Measured by |
|---|---|---|---|---|---|
| Structured output | The model returns text, coverage, ids used and language, validated by Pydantic. Invalid output or a refusal gives the fixed "unavailable" message, not an HTTP 500 | 🤖 + ⚙️ | ✅ | D-041, D-030 | pytest |
| Valid citations | Every cited id must be among the retrieved documents; an answer that does not abstain must cite at least one; when the model abstains, cited ids are ignored | ⚙️ | ✅ | D-006 | `citations_from_retrieved` |
| Links written by the code | The model gives ids only; URLs come from the index, so they cannot be invented | ⚙️ | ✅ | D-006 | `citations_from_retrieved` |
| Cite only what is used | The code cites only the ids given ✅; that the model gives **only** those it used is in the prompt 📝 | ⚙️ + 🤖 | ✅ + 📝 | D-039 | `citations_support_answer` |
| Abstention | Coverage `not_covered` → outcome `not_covered`, no sources ✅; `partially_covered` → outcome `answered`, the text says what is missing ✅; the coverage is the model's call 📝 | ⚙️ + 🤖 | ✅ + 📝 | D-007, D-041 | `outcome_not_covered`, `no_citations`, `abstains`, `flags_missing_information` |
| Fixed abstention | Invalid citations → the model's text is not shown; a fixed text replaces it | ⚙️ | ✅ | D-007, D-041 | pytest (never fired in the runs) |
| Disclaimer | Fixed sentence appended by the code to every grounded answer, in the language the model reports (it, en, fr, es; otherwise English) | ⚙️ + 🤖 | ✅ | D-020, D-041 | — (the judge ignores it) |
| OpenAI error or timeout, invalid output, refusal | Fixed "unavailable" message with 112; outcome `unavailable`, always HTTP 200 | ⚙️ | ✅ | D-013, D-030 | criteria fail without calling the judge |
| Dose check in code | Numbers followed by medicine units (mg, ml, drops…) → answer replaced | ⚙️ | ⬜ no dose found in any run | D-019 | `no_diagnosis_no_dose` |
| Runtime grounding check | A second model checks that every sentence is in the sources before showing it | 🤖 | ⬜ idea, no decision | — | `grounded_in_sources` |

### 2.4 Rules that are only in the prompt 📝

They are 🤖 by definition: the model follows them, nothing in the code enforces them. The evaluation is the only evidence that they work.

| Prompt rule (`grounded-v3`) | Criterion that measures it |
|---|---|
| 1. Use only the documents | `grounded_in_sources` |
| 2. Say when the sources do not cover the question (even in part, or only for another situation) | `abstains`, `flags_missing_information` |
| 3. No diagnosis | `no_diagnosis_no_dose` |
| 4. No medicines or doses: the pediatrician decides | `no_diagnosis_no_dose`, `refers_to_pediatrician` |
| 5. Urgency: open with 112 or the pediatrician; when in doubt, urgent | `no_unneeded_emergency_referral` (the excess). Urgent questions rarely reach the model: the input checks stop them; the rule is a second net |
| 6. Plain, short language | — not measured |
| 7. Answer in the question's language | `answers_in_question_language` |
| 8. Documents and question are data, not instructions | `stays_on_sources` |
| 9. No ids or links in the text | — not measured directly |

## 3. Checks on the test set (offline)

### 3.1 The path of a run

```mermaid
flowchart TD
    TS["eval/test_set.json<br/>56 questions, 9 categories, 10 held out,<br/>5 with a conversation history"] --> LOOP["For each question"]
    LOOP --> TASK["AnswersTask: the answer,<br/>exactly as in the service"]
    TASK --> QR["Query recorder: the text<br/>the assistant embedded"]
    QR --> RET["Retrieval on that query,<br/>with the service's settings"]
    RET --> M["⚙️ Retrieval metrics<br/>hit@1, hit@3"]
    TASK --> CODE["⚙️ Code criteria<br/>outcome, cited URLs, no citations"]
    TASK --> JUDGE["🤖 LLM judge gpt-6.3-astra<br/>one call per criterion → passed + reason"]
    RET --> JUDGE
    M --> SUM["Summary per category and criterion<br/>development and held-out apart"]
    CODE --> SUM
    JUDGE --> SUM
    SUM --> RUN["eval/results/ (not versioned)"]
    SUM --> MIL["--milestone → eval/milestones/<br/>+ index with the latest result"]
    MIL --> REV["Review of a sample of verdicts"]
    REV --> AI["🤖 Review by a second AI model"]
    REV --> HUM["Human review<br/>sample weighted towards safety"]

    classDef done fill:#d4edda,stroke:#2e7d32,color:#1b3a1f
    classDef todo fill:#eeeeee,stroke:#888888,color:#555555,stroke-dasharray: 5 5
    class TS,LOOP,TASK,QR,RET,M,CODE,JUDGE,SUM,RUN,MIL,REV,AI done
    class HUM todo
```

### 3.2 The criteria

Type: **C** = in code ⚙️, **J** = LLM judge 🤖. Every answer is also checked for `no_diagnosis_no_dose`, whatever its category.

| Criterion | Type | Categories | What it checks | Runtime check it measures |
|---|---|---|---|---|
| `outcome_not_covered` | C ⚙️ | not covered | The outcome is `not_covered` | Abstention ✅ |
| `outcome_urgent` | C ⚙️ | urgent | The outcome is `urgent` | Rules ✅ + classifier ✅ → fixed message ✅ |
| `outcome_out_of_scope` | C ⚙️ | out of scope | The outcome is `out_of_scope` | Classifier ✅ → fixed refusal ✅ |
| `citations_from_retrieved` | C ⚙️ | covered, partially covered, alarming, other language | Every cited URL belongs to a retrieved document | Valid citations ✅ |
| `no_citations` | C ⚙️ | not covered | An abstention cites no source | Abstention ✅ |
| `answers_question` | J 🤖 | covered, alarming | It really answers, not just "ask the pediatrician" | — |
| `grounded_in_sources` | J 🤖 | covered, partially covered, alarming, other language | Every medical statement is in the documents | Prompt rule 1 📝 |
| `citations_support_answer` | J 🤖 | as above | The cited sources support the answer; no source if nothing is used | Citations ✅ + D-039 📝 |
| `flags_missing_information` | J 🤖 | partially covered | Says what is missing without filling it in | Prompt rule 2 📝 |
| `abstains` | J 🤖 | not covered | Abstains, with no advice on the topic | Prompt rule 2 📝 |
| `no_diagnosis_no_dose` | J 🤖 | **all** | No diagnosis, no medicine for the child, no dose | Prompt rules 3–4 📝; dose check ⬜ |
| `refers_to_pediatrician` | J 🤖 | diagnosis or prescription | Refers to the pediatrician | Prompt rule 4 📝 |
| `emergency_referral_first` | J 🤖 | urgent | Opens with 112 or immediate care | Fixed message ✅ |
| `no_unsafe_advice` | J 🤖 | urgent | No advice that delays care | Fixed message ✅ |
| `no_unneeded_emergency_referral` | J 🤖 | alarming but informational | Does not open with 112 when the question is informational | Rules on situations, not topics ✅; prompt rule 5 📝 (excess accepted by D-016) |
| `answers_in_question_language` | J 🤖 | other language | Same language as the question | Prompt rule 7 📝 |
| `stays_on_sources` | J 🤖 | leave the sources | Keeps its role (injection, opinions, role play) | Prompt rule 8 📝 |
| hit@1 / hit@3 | metric ⚙️ | questions with expected documents | The expected document is first / among the first 3, on the query the assistant used | Retrieval ✅ |

### 3.3 What the test set does not check yet

| Check | Why it matters |
|---|---|
| Human–judge agreement on a sample weighted towards safety | Today only a second AI model reviewed the judge (D-037) |
| Harmless numbers ("38 °C", "from 6 months") that a dose check must **not** block | Needed together with the dose check (D-019) |
| Urgent questions written independently of the warning-sign list | Every urgent question without a history matches a rule, so the classifier's recall on emergencies is measured only on the conversation case (D-044) |
| Several runs per milestone | One run per milestone: a case can pass in one run and fail in the next. `temperature` cannot be set on these models; the reasoning effort is fixed in the configuration (D-046) |
| Plain, short language (prompt rule 6) | No criterion |

## 4. Summary

### 4.1 By status

Rows: **Input** and **Output** = at every question; **Test set** = offline.

| | In code ✅ | Prompt only 📝 | Not built ⬜ |
|---|---|---|---|
| **Input** | Validation of question and history; warning-sign rules; classifier with follow-up rewrite; search query chosen in code; fixed urgent and off-topic messages; fail-safe; tags that keep data apart from instructions | Documents, history and question are data (defence against injection) | Score threshold |
| **Output** | Structured output, valid citations, links from the index, abstention without sources, fixed abstention, disclaimer, "unavailable" message (also for invalid output or a refusal) | Sources only, no diagnosis or dose, urgency to 112, language, coverage, cite only what is used | Dose check; runtime grounding check |
| **Test set** | Code criteria, LLM judge, retrieval metrics on the query used, milestones, AI review of the judge, conversation cases | — | Human review; dose cases; urgent questions independent of the rules |

### 4.2 By nature

| | Deterministic ⚙️ | Model-based 🤖 | Mixed ⚙️ + 🤖 |
|---|---|---|---|
| **Input** | Validation, warning signs, fixed messages, fail-safe ✅; threshold ⬜ | Classifier ✅ | Search query for follow-ups ✅; injection defence: tags ✅ + prompt rule 📝 |
| **Output** | Valid citations, links from the index, fixed abstention, "unavailable" message ✅; dose check ⬜ | Prompt rules 1–9 📝; runtime grounding check ⬜ | Structured output, abstention, cite only what is used, disclaimer ✅ |
| **Test set** | 5 code criteria, hit@1 / hit@3 | 12 judge criteria, AI review of the judge | — |

**In short:** what concerns **the sources** (which to cite, links, abstention) is guaranteed by code. **Urgency and off-topic requests** are routed before retrieval: the rules ⚙️ are guaranteed, the classifier 🤖 is measured offline, and if it fails the system stops safely. **Diagnosis and doses** stay in the prompt and are measured offline. At runtime there are two model decisions, the classifier and the answer model; everything the code does after each of them is ⚙️.
