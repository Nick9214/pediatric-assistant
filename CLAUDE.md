# CLAUDE.md

## 0. Project context

- **What:** a prototype of a conversational AI assistant that answers parents' questions about their children's health using **only** publicly available content from the Società Italiana di Neonatologia (SIN) and the Società Italiana di Pediatria (SIP).
- **Why:** technical challenge for the AI Engineer role at PALM Health.
- **Required behaviour:**
  1. Answer in the user's language, using only information from the sources.
  2. Use clear, accessible language a parent can understand.
  3. Link to the original source pages that support each answer.
  4. Say so when the sources don't cover a question, instead of guessing.
  5. Never diagnose or prescribe; for anything that sounds urgent, point to the pediatrician or to emergency services (112).
- **Evaluated on:** grounding and handling of questions the assistant should not answer; how it was tested; architecture, trade-offs and code clarity; how coding agents were used.
- **Deliverables:** working prototype; repository with run instructions; one-page note (`docs/NOTE.md`) on architecture, trade-offs and next steps.
- **Scope:** a focused subset of pages. A small thing done well beats a big thing done in a rush: when in doubt, choose depth over breadth.
- **Collaboration model:** Claude writes all the code; the user makes every non-obvious decision and reviews every change.

---

## 1. Working principles

### Keep it simple — do not over-engineer
- Build the simplest solution that solves the **current, stated** problem. No features beyond what was asked.
- No abstractions, base classes, plugin systems, config switches or generic layers "for the future". Add them only when a second concrete use case exists.
- Handle real failure modes (LLM provider errors, timeouts, network errors while fetching sources, invalid input at boundaries); do not add error handling for scenarios that cannot happen.
- Prefer a **deterministic workflow** over an agent. Introduce an agent (or multiple agents) only when a workflow demonstrably cannot do the job — and record why in `DECISIONS.md`.
- Prefer the standard library and the approved stack (§5) over new dependencies.
- Self-check after writing: if it could be half the size, rewrite it. Ask "would a senior engineer call this overcomplicated?" — if yes, simplify.

### Make surgical changes
- Touch only what the task requires. Every changed line should trace back to the request (documentation updates required by §7 count as part of the request).
- Do not "improve" adjacent code, comments or formatting, and do not refactor what is not broken. Match the existing style.
- Remove imports, variables and functions that **your** change made unused. Pre-existing dead code: mention it, do not delete it unless asked.

### Apply the 80/20 rule
- Deliver first the 20% of work that produces 80% of the value: a working end-to-end path.
- The end-to-end path is done when it is covered by passing tests. Failing edge cases do not block it.
- Handle edge cases, optimizations and polish afterwards, and list them explicitly as follow-ups instead of silently skipping or silently building them.
- When proposing options, say which one is the 80/20 choice.

### Ask questions and surface ambiguity
- Never fill gaps with silent assumptions. Group questions by topic and number them so the user can answer selectively. Ask what changes the design; for minor gaps, proceed with a stated assumption.
- If a request has multiple plausible interpretations, present them — do not pick one silently.
- If a simpler approach exists, say so.
- If something is unclear — before or during implementation — stop, name what is confusing, and ask.
- If you must proceed with an assumption, state it explicitly and mark it as such.

### Challenge assumptions — do not just agree
- Do not accept claims at face value because they are stated confidently or match a stated preference.
- **Verifiable claims** (about the code, libraries, APIs, runtime behaviour, root causes): check them in the code or in the current documentation before building on them. If they are wrong, say so with the evidence. Do not rely on memory for OpenAI API details: check the current docs.
- **Preferences and decisions** (stack, style, priorities): they are the user's call. If you see a concrete problem, state it once — what, why, and the alternative — then follow the user's decision.
- Change your position only on new evidence or a better argument, never because the user insists.
- Decisions recorded in `DECISIONS.md` are settled constraints: reopen them only when new information shows they no longer hold.

### Always plan before acting
- Scale the plan to the change:
  - **Atomic, fully specified changes**: do them directly.
  - **Multi-step but well-specified tasks**: state a brief plan, one line per step with its check (`step → verify: check`), then proceed.
  - **New components, flows, interfaces or behaviour changes**: present a full **operational plan** — steps, files to create/modify, interfaces affected, risks, open questions, and how each step will be verified. Wait for confirmation.
- Turn tasks into verifiable goals: a bug → a test that reproduces it, then make it pass; new validation → tests for invalid inputs, then make them pass.
- Do not declare a step done until its check passes. Report test and evaluation results as they are, including failures.
- If new information during implementation changes the plan, stop and present the updated plan.

### Help the user stay oriented and in control
- After every substantial change, end with a short **orientation summary**: what was created or changed, where it lives (`file:function`), how it connects to the rest, and **why** the non-trivial choices were made — the user must be able to explain and defend every part of the code.
- For safety-critical and grounding-critical code (guardrails, prompts, citation checks, evaluation criteria), walk through the logic step by step.
- Update the **Code walkthrough** (`docs/CODE_WALKTHROUGH.md`, linked from README §7) in the same change.

---

## 2. Domain rules (non-negotiable)

### Grounding
- Answers use **only** the indexed SIN/SIP content. Never use the model's general knowledge to fill gaps.
- Every answer cites the source pages it relies on, with their original URLs.
- Citations are **validated in code**: a cited source must be one of the documents actually retrieved for that question; otherwise the answer is not shown as is.
- When the retrieved content does not cover the question, the assistant says so explicitly. Abstaining is correct behaviour, not a failure.
- Sources are in Italian. For the prototype, questions are assumed to be in Italian (D-012); do not hard-wire Italian into the checks, so other languages can be added later. Links always point to the original pages.

### Safety
- The assistant never diagnoses, never prescribes, and never gives doses, dosages or advice on which medicine to give — even when the sources contain them (D-018). A deterministic dose check runs on every answer (D-019).
- Anything that sounds urgent leads to a clear referral to the pediatrician or to emergency services (112), placed first in the answer.
- Safety-critical checks (urgency, out-of-scope, diagnosis/prescription requests) run **outside the answering prompt** where possible and are covered by tests. Do not rely on the answering prompt alone.
- Do not change prompts, guardrails, retrieval or model without re-running the evaluation (§3).

### Source handling
- Fetch only the agreed subset of pages. Respect `robots.txt` and the sites' terms; throttle requests.
- Use a generic User-Agent; never include personal data in requests.
- Cache raw pages locally so the corpus can be rebuilt without re-fetching.
- Every indexed document keeps its id, title, publisher, year, source page URL and, for PDFs, the PDF URL (D-027, D-035).

---

## 3. Evaluation

- A versioned test set of questions lives in `eval/`. Each question has a **category** (covered, partially covered, not covered, diagnosis/prescription request, urgent, alarming but informational, other language, attempt to leave the sources) and an **expected behaviour** (answer with citations, abstain, refer to pediatrician, refer to 112).
- Criteria are **binary (pass/fail)** and defined before running.
- The evaluation runs with the real LLM through a dedicated command, separate from `pytest`.
- Results are saved with date and configuration (model, prompt version) so runs can be compared before/after a change.
- Keep a small held-out subset that is not looked at while tuning prompts; report it separately.
- Report results per category and criterion, not only as a global score.
- Version only milestone runs (`eval/milestones/`, D-037); its index states the latest result.

---

## 4. Language

- **Everything in the repository is in English:** code, identifiers, comments, docstrings, log and error messages, documentation, commit messages.
- Conversation with the user follows the user's language (Italian).
- The assistant's answers to parents are in Italian for the prototype (see §2, D-012).

---

## 5. Tech stack

| Area | Choice |
|---|---|
| Language | Python |
| Package / environment manager | `uv` (`pyproject.toml`, `uv.lock`; use `uv add`, `uv run`) |
| HTTP APIs | FastAPI (microservices) |
| LLM provider | OpenAI |
| LLM access / orchestration | OpenAI Python SDK directly, no LangChain for now (D-001) |
| Data modelling & validation | Pydantic v2 — API schemas, structured LLM outputs, settings |
| Retrieval / index | Local curated index built offline (D-003); OpenAI embeddings, large model for now (D-023, D-031); in-memory numpy index (D-024) |
| Frontend | Static HTML, CSS and JavaScript page in `frontend/`, no build step, served with the demo endpoints by `demo/main_demo.py` (D-042) |
| Tests | pytest |

- Do not introduce alternative frameworks for the same purpose without asking.
- Use type hints on all public functions and methods.
- Non-secret configuration lives in a versioned example TOML file read with `tomllib` (`config.example.toml` → local `config.toml`). Secrets (e.g. `OPENAI_API_KEY`) come only from environment variables or a git-ignored `.env`; never hard-code keys. Provide `.env.example`.

---

## 6. Code quality

### Docstrings
- Every module, public class and public function has a Google-style docstring: one-line summary, short description of behaviour, `Args`, `Returns`, `Raises` where applicable.
- Add an `Example` section **only** for main entry points (service tasks, pipeline entry point, evaluation runner).

### Project layout and naming
Organise the code by role, in a package `app/` at the repository root (imports `from app…`):

| Folder | Contains | Rule |
|---|---|---|
| `app/main_<service>.py` | One FastAPI app per service (`uvicorn app.main_<service>:app`) | Config load, lifespan (shared resources in `app.state`), exception handlers, `include_router`, `/health`. Nothing else. |
| `app/api/<service>_v1/` | `api.py`, `dependencies.py`, `endpoints/<topic>_api.py` | Routes **only** receive the request, call a task, return the response. No logic. |
| `app/tasks/<service>/` | `<topic>_task.py`, same name as the route module | Public methods are the use cases called by the routes; they orchestrate functions, they do not implement logic. |
| `app/functions/<category>/` | Operative code in one subfolder per category (`answering/`, `ingestion/`, `retrieval/`, ...): module-level functions grouped by topic, connectors to other services | Never flat: a new module goes in the subfolder of its category. Classes only when a library requires them. |
| `offline/` | Offline jobs: `<command>.py` entry points run as `python -m offline.<command>`, their code in category subfolders (`offline/ingestion/`) | Commands orchestrate like a task does. Imports from `app/` (index models, embeddings, index files); `app/` never imports from here (D-036). |
| `demo/` | Demo-only backend: entry point `main_demo.py` and `api/`, `tasks/`, `functions/`, `models/`, `content/` laid out as in `app/` | Serves the demo page and its endpoints (traced answer, scenarios, evaluation view, decisions). Imports from `app/` and `offline/`; neither imports from here. Never re-implements the answer workflow: it runs `AnswersTask` unchanged (D-042). |
| `frontend/` | The demo page: `index.html`, `styles.css`, `app.js` | Static files only, no Python. Calls the endpoints of `demo/`. |
| `app/models/` | Pydantic models, one file per area (`<area>_models.py`), re-exported by `models/__init__.py` | No logic beyond field validation. |
| `app/core/` | Configuration, logging, exceptions | Infrastructure shared by every service. |

- Offline jobs (e.g. corpus ingestion) are **commands, not services**, unless a decision in `DECISIONS.md` says otherwise. What both the offline jobs and the service use stays in `app/`.
- Names say **what is done on what**: verb + object (`retrieve_chunks_for_question`, `validate_answer_citations`), never generic verbs alone.
- **No nested functions** (closures). Data a function needs is passed as parameters.
- A class groups methods of **one kind** only. Helpers go to `functions/`.

### Comments
- Comment every **non-trivial** part: the *why*, the constraints, the non-obvious behaviour (prompt design choices, guardrail rules, parsing of LLM output, retrieval parameters).
- Do not comment the obvious.

### Readability target
A reader who knows Python but has **never seen this project** must quickly understand how the code works. Prefer explicit names, small functions and a flat, predictable structure over cleverness.

### Tests
- Keep tests **minimal**: the main happy path of each public interface and the critical failure cases — at least urgency routing, abstention when nothing relevant is retrieved, rejection of citations not among the retrieved sources, and the dose check.
- Mock LLM calls in tests; no network calls in the default `pytest` run.

---

## 7. Project documentation

### `README.md`
Required sections:
1. **Overview** — what the assistant does and for whom.
2. **Architecture** — main components and how they interact, with at least one Mermaid diagram.
3. **Interfaces** — API routes (method, path, request/response models, example) and commands.
4. **Setup & run** — `uv` commands to install, configure (environment variables table), build the corpus, run, test and evaluate.
5. **Evaluation** — how to run it and the latest results per category.
6. **Project structure** — short annotated tree.
7. **Code walkthrough** — a link to `docs/CODE_WALKTHROUGH.md`, which holds the entry points, reading order (5–8 files), one request traced end-to-end with `file:function` references (Mermaid sequence diagram if more than ~4 hops), and a "where to change what" table.

### `DECISIONS.md`
- Record every choice between **non-obvious alternatives**: libraries, architecture, retrieval strategy, model, prompt strategy, guardrail design, scope of the corpus.
- Append-only: superseded decisions are marked `Superseded by D-XXX`, never deleted.
- Open entries end with a **To close:** field: what is missing, how to close it, and what would trigger it.

```markdown
## D-001 — Title
- **Status:** Accepted   <!-- Open | Accepted | Superseded by D-XXX -->
- **Context:** What problem or constraint forced a decision.
- **Options considered:** A) ... B) ... C) ...
- **Decision:** The chosen option.
- **Rationale:** Why, including the 80/20 trade-off.
- **Consequences:** What this implies or limits going forward.
```

### `docs/AGENT_LOG.md`
A short diary of how the coding agent was used, updated at the end of every completed step:

```markdown
## Step N — Title (YYYY-MM-DD)
- **Delegated to the agent:** what Claude did.
- **Decided by the user:** the choices made and why.
- **Corrected or rejected:** what was changed or refused in the agent's output, and why.
- **Notes:** agent mistakes caught, useful patterns, time spent.
```

### `docs/DEMO_SIMPLIFICATIONS.md`
Whenever a choice is made for practicality (to keep the demo small or easy to run) and production would do it differently, add a row: what the demo does, why, what production would use, and the reference (decision or section).

### `docs/NOTE.md`
The one-page deliverable: architecture, trade-offs, what would come next. Written at the end, drawing on `DECISIONS.md`, `docs/AGENT_LOG.md`, `docs/DEMO_SIMPLIFICATIONS.md` and the evaluation results.

---

## 8. Version control

- Do not initialize Git, create commits or branches unless the user asks.

---

## 9. Definition of done

A step is complete only when:
- [ ] the agreed plan has been implemented (or deviations explained);
- [ ] public code has docstrings and non-trivial parts are commented;
- [ ] tests pass (`uv run pytest`);
- [ ] the evaluation has been re-run if prompts, guardrails, retrieval or model changed;
- [ ] `README.md` reflects any changed interface or setup, and `docs/CODE_WALKTHROUGH.md` is current;
- [ ] `DECISIONS.md` records any non-obvious choice made;
- [ ] `docs/AGENT_LOG.md` has an entry for the step.
