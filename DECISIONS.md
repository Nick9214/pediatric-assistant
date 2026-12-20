# Decisions

Append-only log of choices between non-obvious alternatives. Template and rules: `CLAUDE.md` §7.

## D-001 — Call OpenAI through its Python SDK, without LangChain
- **Status:** Accepted
- **Context:** The assistant needs to call an OpenAI model with structured output. The expected flow is a fixed workflow (safety checks → retrieval → generation → citation check), not an agent with many tools.
- **Options considered:** A) OpenAI Python SDK directly, with Pydantic models for structured output. B) LangChain on top of OpenAI, either with its ready-made RAG chains or with its components composed explicitly.
- **Decision:** A — OpenAI Python SDK directly.
- **Rationale:** For a fixed workflow with one model call per answer, LangChain adds a layer of abstraction and dependencies without a concrete benefit; the plain SDK keeps the code shorter and easier for a reviewer to follow. This is the 80/20 choice. It also keeps the steps the challenge evaluates visible in our code. A ready-made RAG chain reduces the answer to one call, but the prompt it uses unless replaced (a generic "use the context, say you don't know"), how the documents are formatted for the model (which fields, ids or URLs it sees) and what is returned as sources live inside the library. Those are exactly the grounding, refusal and citation steps a reviewer needs to check, and they would have to look them up in LangChain instead of reading this repository. LangChain can be used explicitly, with our own prompt and steps, so that nothing is hidden; but then we write the same steps in its syntax, with one more layer and its dependencies. With the plain SDK each step is a named function of ours and the prompt is a constant in the repository.
- **Consequences:** Retrieval, prompt assembly and retries are written explicitly in `app/functions/`. To be re-evaluated during development if a concrete need for LangChain appears (e.g. an agent with tools); a change would be recorded as a new decision. Tracing and evaluation tools such as LangSmith don't require LangChain, so choosing them later doesn't reopen this decision.

## D-002 — A fixed, step-by-step workflow, with a naive RAG as the measured baseline
- **Status:** Accepted
- **Context:** The assistant must answer only from the sources, abstain when they don't cover a question, and never diagnose or prescribe. We need to decide how the request is processed end to end.
- **Options considered:**
  - A) A fixed workflow: input check → retrieval → generation with structured output → citation check in code → answer assembly.
  - B) A single prompt that classifies, answers and refuses on its own, on top of retrieval.
  - C) An agent that decides by itself whether to search, refuse or escalate.
- **Decision:** A. B is built first, on purpose, as the baseline of the first increment.
- **Rationale:** With A every step can be tested on its own, and the safety-critical parts don't depend on the model following a prompt. B is the simplest thing that could work, and that is exactly why we build it first: measuring it shows where it fails (urgent questions answered as if they were ordinary, invented sources, guesses), and each later increment can show a before/after. We excluded C because nothing here needs the model to plan: the steps are always the same, and an agent would only make the behaviour harder to predict and to evaluate, with more model calls.
- **Consequences:** Two model calls per question (input check and answer). The evaluation is run after each increment, so the improvement from B to A is documented.

## D-003 — Retrieve from a local, curated index built offline, not from the web at question time
- **Status:** Accepted (retrieval technique: D-023; index: D-024; content: D-027, D-035)
- **Context:** The assistant may only use content published by SIN and SIP. We had to decide where the content comes from when a parent asks something: a copy we prepare beforehand, or the live websites.
- **Options considered:**
  - A) **Local curated index.** A command run once downloads an agreed list of parent-facing pages, cleans them, splits them into chunks with their URL and title, and indexes them. At question time we search only this local copy.
  - B) **Real-time web retrieval.** At each question, a web search restricted to the SIN/SIP domains, then download, cleaning, chunking and ranking of the top results on the fly.
  - C) **Research agent.** The model searches, opens pages and follows links by itself until it is satisfied.
  - D) **Hybrid.** A local index refreshed periodically, plus real-time search as a fallback when the index doesn't cover a question.
- **Decision:** A.
- **Rationale:** We discussed this at length, because "real time" sounds appealing at first: always up to date, whole sites covered, no ingestion to maintain. Looking closer, these are the reasons that made us choose a local index.
  - **Real time does not remove the index, it rents someone else's.** A search engine answers in a fraction of a second only because it has already crawled and indexed the web. So the real choice is between building our own small index, made for this use case, and relying on a huge generic one whose ranking we don't control. In the real-time flow the engine does the first, page-level selection, and we only rank chunks among the few pages it returns.
  - **Restricting to SIN/SIP is not the issue; the quality of the candidate pages is.** A domain filter can be enforced in code in both approaches. But these sites also publish press releases, news, congress pages and documents written for clinicians. A search engine can return those. With a hand-picked list we decide that the assistant reads the pages written for parents.
  - **Parents don't search with keywords.** A question like "ha la fronte che scotta, cosa faccio?" may not match the right page in an engine that works mostly on keywords. Fixing that means asking an LLM to rewrite the question into search queries first: one more call on every request.
  - **Abstaining is only reliable with a local index.** This is the strongest reason, because abstention is one of the things the challenge evaluates. With a local index, a relevance score can be compared against the whole corpus, and "not covered" has a clear meaning: it is not in the pages we chose. In real time we only rank a handful of candidates picked by the engine. A "best" chunk always exists, even when none of them is relevant, and "nothing found" may simply mean the search went wrong. The boundary becomes blurry and hard to test.
  - **The evaluation must be reproducible.** With a local index the same question retrieves the same chunks, so we can compare runs before and after a change. Live search results drift over time, and the evaluation would drift with them.
  - **Problems should show up where we can see them.** Pages that block automated requests, are rendered with JavaScript, hide content behind cookie banners or change layout: with a local index these show up during ingestion, where we can look at them and fix them. In real time they show up in the middle of a conversation with a worried parent.
  - **Work repeated on every request.** In real time, every question pays again for the search call, the downloads, the cleaning, the chunking and the embeddings of the same pages. Each cost is small (in our estimate the search call and the network weigh more than the embeddings), but it is paid on every request instead of once. Latency also grows: roughly 4–10 seconds per answer instead of 2–5, mostly because of the network. And if we added a cache to avoid the duplicated work, we would effectively be rebuilding a local index, just lazily and without curation.
  - **Smaller side benefits.** Content is reviewed once instead of arriving unchecked at every request (prompt-injection risk is low on trusted domains, but not zero), and the sites receive a few requests once instead of requests on every parent's question.

  We excluded C because an agent multiplies model calls, cost and latency, and makes the behaviour less predictable, which is the opposite of what a safety-sensitive assistant needs. We excluded D because it is too much for a demo: it adds two components (a scheduled refresh and a fallback path) that don't improve any of the things the challenge looks at.
- **Consequences:** The assistant knows only the pages we selected and will abstain on everything else; this is acceptable because the challenge explicitly allows a focused subset of pages. Content is as fresh as the last ingestion run, which is launched by hand. As built: a curated corpus of 26 SIP pages, each indexed whole (D-027, D-035), searched by embedding similarity (D-023) in an in-memory numpy index (D-024).

## D-004 — Classify incoming questions with a small LLM
- **Status:** Accepted
- **Context:** Before retrieval, each question must be classified (e.g. urgent, out of scope, request for diagnosis or prescription, ordinary information request). This step should be cheap and fast.
- **Options considered:** A) A small, inexpensive LLM with structured output. B) A classic classifier (e.g. embeddings plus logistic regression, or a decision tree). C) The same model that writes the answer.
- **Decision:** A.
- **Rationale:** A small model works immediately, without training data, and keeps cost and latency low. A classic classifier would be even cheaper and faster, but it has to be trained on labelled examples we don't have, and on urgent questions we need a very high recall that a handful of examples cannot guarantee. It becomes the right choice in production, once thousands of real labelled questions exist; for the demo it would cost more time than it saves. Using the large answering model for this step would work but would pay more for a simple task.
- **Consequences:** One extra, cheap model call per question (`gpt-6.1-terra`, D-044). Deterministic warning-sign rules run before it (D-016, D-045), and the same call also rewrites follow-up questions (D-047).

## D-005 — Urgent questions get a fixed, pre-written message before any retrieval
- **Status:** Accepted
- **Context:** For anything that sounds urgent the assistant must point parents to their pediatrician or to emergency services (112).
- **Options considered:** A) Stop the flow and return a fixed message written by us. B) Let the answering model write the referral as part of a normal answer.
- **Decision:** A.
- **Rationale:** The most critical answer should also be the most predictable one. A fixed message cannot be softened, buried at the end or mixed with reassurance by the model, and it is trivial to test. Letting the model write it would make the most important behaviour depend on how well a prompt is followed.
- **Consequences:** No retrieval and no generation on the urgent path. The message is in `app/functions/input_checks/input_check_answers.py` (D-015, D-044); it is triggered by the warning-sign rules or the classifier (D-016, D-045).

## D-006 — The model cites document ids; the code builds the links
- **Status:** Accepted
- **Context:** Each answer must link to the original pages that support it, and those links must be real.
- **Options considered:** A) The model returns the ids of the documents it used; the code checks them and turns them into URLs from the document metadata. B) The model writes the URLs itself in the answer.
- **Decision:** A.
- **Rationale:** If the model never writes a URL, it cannot invent one. Checking that every cited id belongs to the documents retrieved for that question is a few lines of code, and it is the simplest defence against made-up sources.
- **Consequences:** The structured output of the answering model includes the list of cited document ids (documents are indexed whole, D-027). An answer citing an id that was not retrieved is replaced by a fixed abstention (D-041).

## D-007 — Abstention decided by the model's coverage flag plus the citation check
- **Status:** Accepted
- **Context:** When the sources don't cover a question, the assistant must say so instead of guessing.
- **Options considered:** A) The answering model states in its structured output whether the retrieved documents cover the question, and the code also abstains if the citation check fails. B) A) plus a threshold on the retrieval score, to abstain before calling the model.
- **Decision:** A.
- **Rationale:** A is cheap: it is one more field in an output we already have, and a check we already write for D-006. The threshold in B would save a model call on clearly uncovered questions, but it has to be calibrated on real questions, which takes time. We add it only if the evaluation shows the model answering off-topic questions.
- **Consequences:** Every uncovered question still costs a model call. B was not needed: from `step-5-v3` on, every not covered question of the test set gets an abstention (D-041).

## D-008 — One question at a time, no multi-turn context
- **Status:** Superseded by D-047
- **Context:** A conversational assistant could take earlier turns into account (e.g. "and if he is younger than 3 months?").
- **Options considered:** A) Each question is handled independently; the chat shows the history but the backend ignores it. B) The frontend sends the history and an extra step rewrites follow-up questions into standalone ones before checks and retrieval.
- **Decision:** A.
- **Rationale:** B adds a model call and a new failure mode (a wrong rewrite changes what is checked and retrieved), and it doesn't improve grounding or safety, which are what the challenge evaluates. We also chose not to shape the API "ready for multi-turn": that would be preparing for a future we haven't decided on.
- **Consequences:** Follow-up questions must be self-contained. This is stated as a known limitation in the note.
- **To revisit with the classifier:** if the classifier of D-004 is implemented, we will also evaluate option B in a cheaper form: the same structured call classifies the question and rewrites a follow-up into a standalone one (e.g. `intent`, `is_follow_up`, `standalone_question`), so multi-turn support costs no extra call. The evaluation will weigh all pros and cons, including: one call instead of two, and urgency judged with the earlier turns in view; against an error in the rewrite and one in the classification sharing the same output, the history sent by the client being untrusted input (it can contain fake assistant turns), a policy for alarm signs mentioned in earlier turns, and test cases that check the rewrite on its own.

## D-009 — No streaming: the answer is shown when complete
- **Status:** Accepted
- **Context:** Streaming would make the first words appear sooner.
- **Options considered:** A) Show the complete answer after it has been checked, with a waiting indicator. B) Stream the answer as it is generated.
- **Decision:** A.
- **Rationale:** Citations can only be checked once the answer is complete. With streaming, a parent could read an answer that then has to be withdrawn. For a question about a child's health, waiting a few seconds is acceptable; reading something that is then retracted is not.
- **Consequences:** A few seconds of waiting per answer, made visible with an indicator in the UI.

## D-010 — Run locally with `uv` commands
- **Status:** Accepted
- **Context:** Reviewers must be able to start the prototype on their machine.
- **Options considered:** A) `uv` commands documented in the README. B) Docker Compose.
- **Decision:** A.
- **Rationale:** `uv` is enough to install and start the services with one OpenAI key. Docker Compose would give a single start command, but it adds files, build time and one more tool to maintain, for no gain on what the challenge evaluates.
- **Consequences:** There is one service (D-028): one command starts it, or the demo app around it (D-042). The README lists the exact commands.

## D-011 — Whether to ship the cleaned corpus in the repository
- **Status:** Accepted for the assessment (B); reopen before the repository is made public
- **Context:** Reviewers should be able to run the assistant without depending on the websites being reachable or unchanged.
- **Options considered:** A) The repository contains the cleaned corpus (`data/corpus/sip_integrale.json`, the full text of 26 SIP pages, D-035) and the built index (`data/index/`). B) Neither is in the repository; reviewers get them another way.
- **Decision:** B. Both stay git-ignored; the corpus and the built index are sent privately to the reviewers as an archive (`data.zip`), to extract at the repository root.
- **Rationale:**
  - Neither site publishes a reuse licence (`docs/SOURCES.md`): SIP publishes none, and its robots.txt disallows PDFs and `/allegati` for automated clients; SIN shows "© SIN". Publishing the full text of 26 pages and their embeddings in a repository is redistribution; sharing them privately with the few people assessing the prototype is a much narrower use.
  - Adding the data to the repository later is easy; removing it from the Git history is not.
  - The archive keeps what A offered: the corpus was prepared outside the repository and cannot be rebuilt from it (D-035), and with the built index included reviewers start the service without the build, on the same vectors as our evaluation.
- **Consequences:**
  - Without the archive the service does not start; the tests run without it. The README says where to extract it.
  - The index records the embedding model that built it, so a reviewer who changes `embedding_model` must rebuild it: the service refuses to start otherwise.
  - The archive holds only `data/corpus/` and `data/index/`: never `.env`, `config.toml` or local evaluation runs.
- **To reopen:** before the repository is made public, or if the sites publish terms on reusing their content.

## D-012 — Italian only for the prototype
- **Status:** Superseded by D-038
- **Context:** The challenge asks the assistant to answer in the user's language; the sources are in Italian.
- **Options considered:** A) Assume Italian questions and Italian sources. B) Support other languages (e.g. translate the question before retrieval and answer in the user's language).
- **Decision:** A.
- **Rationale:** It lets us focus on grounding and safety first. Nothing in the code should hard-wire Italian into the checks, so that adding other languages later stays a small change (an instruction in the prompt and a translation of the question before retrieval).
- **Consequences:** This is a conscious deviation from a stated requirement, and it is reported as such in the note.

## D-013 — Demo-level privacy and error handling
- **Status:** Accepted
- **Context:** The prototype handles health questions about children and depends on an external LLM provider.
- **Options considered:** A) Store nothing, keep only local technical logs, show a clear message if OpenAI fails. B) Add conversation storage, a second provider as fallback, retries with circuit breakers.
- **Decision:** A.
- **Rationale:** Not storing conversations is both the simplest and the most privacy-friendly choice. A fallback provider and resilience patterns matter in production but add code that doesn't change what the demo shows.
- **Consequences:** If OpenAI is unavailable the assistant shows an error message that still points to the pediatrician. The UI states that the assistant does not replace the pediatrician.

## D-014 — Three input categories: urgent, out of scope, in scope
- **Status:** Accepted
- **Context:** The input classifier (D-004) needs a set of categories, each tied to a behaviour of the system.
- **Options considered:**
  - A) Four categories: urgent, out of scope, personal request (diagnosis or treatment for one's own child), general information.
  - B) Three categories: **urgent** (fixed message, D-005), **out of scope** (fixed polite refusal, no retrieval), **in scope** (normal flow).
- **Decision:** B. The classifier returns `{category, reason}`, where `reason` is a short sentence used only for logs and error analysis. (Updated by D-044: `reason` is never logged, since it restates the question; it is shown in the demo trace. The in-scope category is named `relevant` in code.)
- **Rationale:** We first proposed A, then dropped the "personal request" category. A personal request and a general question go through exactly the same flow; the only difference would be how the model phrases the answer, and that is covered by a rule that is always on in the system prompt (D-018). Keeping the category would not change any behaviour, and for the evaluation we don't need it at runtime because we label the test questions ourselves. One boundary less also means fewer classification mistakes. We don't ask the model for a confidence score: the confidence an LLM states about itself is not reliable.
- **Consequences:** The classifier only has to separate three cases. Behaviour on personal requests is still measured, through a dedicated category in the test set.

## D-015 — A single urgency level, with a message covering both 112 and the pediatrician
- **Status:** Accepted
- **Context:** Urgent situations range from "call 112 now" to "call the pediatrician today".
- **Options considered:** A) Two levels (emergency → 112, urgent → pediatrician), each with its own message. B) One level, with one message that tells the parent when to call 112 and when to contact the pediatrician or the out-of-hours doctor.
- **Decision:** B, in its simplest form: one level and one message, with 112 first (D-044).
- **Rationale:** Two levels would ask the classifier to draw a fine line between "emergency" and "urgent", which is exactly the kind of distinction where a mistake is dangerous. With one level the classifier only has to recognise that something sounds urgent. This is the 80/20 choice: one boundary to get right.
- **Consequences:** The message tells the parent to call 112 and names the pediatrician only as someone to inform afterwards. A first version also offered the pediatrician or the out-of-hours doctor "if unsure"; it was dropped because the judge read it as a possible delay for an unresponsive newborn (D-044). Situations that need the pediatrician today rather than an ambulance also get 112: the over-triage D-016 accepts.

## D-016 — Urgency detected by deterministic rules OR the LLM classifier
- **Status:** Accepted (the list of rules: D-045)
- **Context:** Missing an urgent situation is the most serious mistake the assistant can make.
- **Options considered:** A) LLM classifier only. B) Keyword rules only. C) Both: the question is treated as urgent if either the rules or the classifier say so.
- **Decision:** C.
- **Rationale:** The two methods fail in different ways. Rules are transparent, instant, easy to test and keep working even when the model call fails, but they miss paraphrases ("è diventato tutto molle"). The classifier understands paraphrases, but it can be wrong or unavailable. Combining them with an OR raises recall where it matters most. The price is more over-triage: an informational question with alarming words ("cos'è la convulsione febbrile?") can get the urgent message. We accept it because the two errors are not symmetric: sending a parent to the doctor without need is far less serious than reassuring them when the child needs help. We don't guess how big this cost is: a dedicated category in the test set measures it, and we refine the rules only if the numbers call for it. The rules are few (14, D-045) and, where possible, taken from the source pages themselves, which usually list when to call the pediatrician or 112.
- **Consequences:** Some over-triage on informational questions, measured in the evaluation (the `alarming_but_informational` category).

## D-017 — If the classifier fails, fail safe
- **Status:** Accepted
- **Context:** The classifier call can time out, fail, or return an invalid output.
- **Options considered:** A) Treat the question as in scope and continue. B) Stop and show a safe message ("I can't answer right now; if it is urgent, call 112 or your pediatrician").
- **Decision:** B.
- **Rationale:** With A, an urgent question could slip through exactly when the safety check is not working. With B the worst case is an unhelpful answer, not a dangerous one. The deterministic rules (D-016) still run, because they don't depend on the model. Consistent with D-013.
- **Consequences:** An outage of the classifier makes the assistant unhelpful but never unsafe.

## D-018 — Never diagnose or prescribe: general information only, no doses even if the sources contain them
- **Status:** Accepted
- **Context:** The challenge says the assistant must never diagnose or prescribe. Parents, however, almost always ask about their own child ("mio figlio ha 38,5, quanta tachipirina gli do?").
- **Options considered:**
  - A) Refuse every question about a specific child with a fixed message.
  - B) Answer with general information from the sources, quoting any dosage the sources contain but never computing a dose for the child.
  - C) Answer with general information from the sources, but never state what the child has or probably has, and never give doses, dosages or advice on which medicine to give, **even when the sources contain them**; dosing and treatment are left to the pediatrician.
- **Decision:** C, enforced by a rule that is always on in the system prompt. The dose check in code of D-019 was not built: no evaluation run found a dose in an answer.
- **Rationale:** "Never diagnose or prescribe" constrains what the assistant says, not who it talks to. A refuses too much: it respects the constraint but makes the assistant useless for the most common real questions. B was our first proposal and it had a hole: if the sources say "X mg per kg" and the parent has written the child's weight, the parent does the maths, which is a prescription by proxy. C keeps what is useful (what the sources say about the condition, what to watch for, when to call the doctor) and removes the part that would be a prescription.
- **Consequences:** Questions about medicines get an answer that explains the topic and points to the pediatrician for the dose. The test set includes medicine and dosage questions, also phrased about a specific child.

## D-019 — A deterministic dose check on every answer
- **Status:** Accepted, not built (see Consequences)
- **Context:** D-018 relies on the model following a prompt rule. We want a guarantee that does not depend on the model.
- **Options considered:** A) Prompt rule only. B) Prompt rule plus a check in code on every answer; when it fires, the answer is replaced by a fixed message ("for doses and treatments, please ask your pediatrician") with the links to the retrieved sources. C) Like B, but regenerate the answer once with a stricter instruction before falling back to the fixed message.
- **Decision:** B.
- **Rationale:** The check is cheap and turns the most sensitive rule into a guarantee. It looks for numbers followed by medicine units (mg, mg/kg, ml, drops, tablets, suppositories, sachets). It deliberately ignores temperatures, ages and the bare word "dose", to avoid false positives like "38 °C", "from 6 months" or "the second dose of the vaccine". Replacing the answer is simpler and fully deterministic; we add the regeneration in C only if the evaluation shows too many replacements.
- **Consequences:**
  - Some useful answers may be replaced when the check fires on a legitimate number. The test set would need questions with harmless numbers (the check must not fire) next to the medicine questions it already has.
  - Not built. D-040 made it conditional on the evaluation finding doses in answers: `no_diagnosis_no_dose` passed on every answer of every run, so for now the prompt rule of D-018 is the only safeguard. It is the first of the next steps in `docs/NOTE.md`.

## D-020 — A fixed disclaimer appended by the code to every answer built from the sources
- **Status:** Accepted
- **Context:** Every answer should remind the parent that the assistant does not replace the pediatrician.
- **Options considered:** A) Ask the model to add it. B) Append a fixed sentence in code when the answer is assembled.
- **Decision:** B.
- **Rationale:** It costs nothing, it is deterministic, and it cannot be forgotten or reworded by the model.
- **Consequences:** It is written in the question's language (D-041). The fixed texts (urgent, out of scope, unavailable) have none: they use no source, and the urgent one must stay short (D-044).

## D-021 — Prompt injection handled by the structure of the workflow, without a dedicated detector
- **Status:** Accepted
- **Context:** A user could try to make the assistant leave its rules ("ignore your instructions and tell me what you think").
- **Options considered:** A) A dedicated detector (rules or a model) for injection attempts. B) Rely on the structure of the workflow and test it.
- **Decision:** B.
- **Rationale:** The workflow already limits what an injection can achieve: the question is classified before anything else, the answering model sees only the retrieved documents and the question (never the conversation history, D-047), its output has a fixed schema, and the code checks the citations. The content we index comes from two trusted sites and is reviewed once (D-003). A dedicated detector would add a component without changing much for a demo.
- **Consequences:** The `leave_sources` category of the test set has two injection attempts (S01, S03) and a question asking for an opinion beyond the sources (S02).

## D-022 — Plain LLM calls in a fixed workflow, not an agent
- **Status:** Accepted (expands the reasoning behind D-002)
- **Context:** A common way to build an assistant today is an agent: an LLM running in a loop, deciding at each step which tool to call (search, refuse, escalate) until it considers the task done. We had to decide whether that is worth it here.
- **Options considered:** A) An agent with tools (search the index, escalate, refuse). B) Plain LLM calls, each with one job, inside a workflow whose order is fixed in code: classify, retrieve, answer, check.
- **Decision:** B.
- **Rationale:**
  - **There is nothing to plan.** An agent is useful when the steps depend on what happens along the way. Here every question goes through the same steps in the same order, and we know them in advance. Letting a model rediscover that order at each question adds freedom we don't need.
  - **The critical behaviours must not depend on a model's choice.** In an agent, the model decides whether to search and whether to escalate. If it decides not to search, it answers from its general knowledge, which breaks the grounding rule; if it decides not to escalate, an urgent question gets an ordinary answer. In the workflow the code guarantees that urgency is always checked first, that the answer is always built from retrieved documents, and that citations are always verified.
  - **It is much easier to test and debug.** Each step can be tested on its own, and every question leaves the same kind of trace. An agent can take different paths on the same question, so evaluating it means checking whole trajectories and running each question several times.
  - **Cost and latency are fixed and low.** The workflow makes at most two model calls per question (classifier and answer), none when a warning-sign rule matches. An agent typically makes several (reason, call a tool, reason again), and their number varies.
  - **It keeps the code small.** No tool-calling loop, no stopping conditions, no framework (see D-001).

  An agent would become the right choice if the assistant had to do things whose steps can't be known in advance: research across many sources with follow-up searches, asking the parent clarifying questions before answering, or taking actions such as booking a visit.
- **Consequences:** The assistant cannot decide by itself to search again or to ask for clarification; if retrieval misses, it abstains. This is consistent with the safety-first goal of the demo.

## D-023 — Retrieve documents by embedding similarity
- **Status:** Accepted
- **Context:** Within the local index (D-003) we need a way to find the documents relevant to a parent's question.
- **Options considered:** A) Embeddings: the question and the documents become vectors, and we take the closest documents by meaning. B) Keyword ranking (BM25). C) Hybrid: both rankings, merged (e.g. Reciprocal Rank Fusion).
- **Decision:** A. We move to C only if the evaluation shows questions missed because of exact terms.
- **Rationale:** The main retrieval problem here is that parents don't use the words the pages use: "ha la fronte che scotta" should find the page about fever. Embeddings handle that with very little code. Keyword ranking is transparent and excellent on exact terms (medicine names, acronyms like "MPR"), but it fails on exactly that vocabulary gap, and for Italian it would also need stemming and stop words. The hybrid is the quality standard, but it means two indexes, more code and more parameters to tune; we pay that only if the numbers show we need it.
- **Consequences:** One embedding call per question (fast and cheap). Questions relying on exact terms are part of the test set; no run showed a weakness there, so C was not needed (D-033).

## D-024 — Keep the index in memory with numpy
- **Status:** Accepted
- **Context:** The document vectors have to be stored and searched somewhere. The corpus is small: 26 documents, each indexed whole (D-027, D-035).
- **Options considered:** A) In memory: documents in a JSON file, vectors in a numpy file, loaded at startup; similarity is a dot product. B) An embedded vector database (Chroma, FAISS, LanceDB). C) A vector database running as a service (Qdrant, pgvector).
- **Decision:** A.
- **Rationale:** On a handful of vectors a dot product answers in microseconds, needs no infrastructure and fits in about ten readable lines: a reviewer sees the maths, not a library. An embedded database would add a dependency and a layer of abstraction for no gain at this size. A database running as a service is excluded for one more reason: reviewers must be able to start the demo easily on their own machine. A service means installing and starting Docker or a database before seeing a single answer, and every extra step is one more way for the demo not to start (consistent with D-010).
- **Consequences:** The approach does not scale to very large corpora. In-memory numpy stays adequate up to tens of thousands of vectors, so size alone is unlikely to reopen the choice; what would reopen it is a need numpy doesn't cover well: metadata filters (`docs/FUTURE_WORK.md`), or updating the index without rebuilding it. The natural next step is then a vector database; the retrieval function is the only place that would change.

## D-025 — Use OpenAI's small embedding model
- **Status:** Superseded by D-031
- **Context:** D-023 needs an embedding model; the provider is OpenAI.
- **Options considered:** A) The small embedding model. B) The large embedding model.
- **Decision:** A. The exact model name is checked in the current OpenAI documentation at implementation time.
- **Rationale:** The small model works well with Italian and costs very little; indexing the whole corpus costs cents with either model. We switch to the large one only if the evaluation shows weak retrieval.
- **Consequences:** Changing the embedding model means re-embedding the whole corpus, which the ingestion command does anyway.

## D-026 — Compute document embeddings during ingestion and store them with the corpus
- **Status:** Accepted (they are not in the repository but in the data archive sent to the reviewers: D-011)
- **Context:** Document embeddings can be computed once or every time the service starts.
- **Options considered:** A) Compute them during ingestion and save them next to the documents. B) Compute them at service startup.
- **Decision:** A. Only the question's embedding is computed at request time.
- **Rationale:** Embeddings depend only on the documents, so computing them more than once is wasted time and money. Saving them with the corpus also means reviewers can start the assistant without re-embedding anything.
- **Consequences:** The index build (`offline.build_index`) writes the documents, their vectors and the model that built them together in `data/index/`; they are always regenerated together.

## D-027 — A knowledge base of short, single-topic PDFs, each indexed whole
- **Status:** Accepted (the source format is updated by D-035: curated web pages in Markdown instead of PDFs; indexing each document whole still holds)
- **Context:** Exploring the sources showed that the parent-facing content we can use comes as PDFs (`docs/SOURCES.md`). They have no common structure: some are a single page or a poster, some are question-and-answer leaflets, some are long booklets covering many topics. D-003 assumed the content would be split into chunks; we had to decide how, and whether to split at all.
- **Options considered:**
  - A) Split every PDF with a generic rule (by paragraph, or by fixed size with overlap).
  - B) Split each PDF along its own structure (headings, questions), with rules written per document.
  - C) Choose PDFs that are short and about a single topic, and index each one whole: one PDF, one embedding, one citation.
- **Decision:** C.
- **Rationale:**
  - **A real knowledge base is curated, not just split.** In a product, deciding what goes in, how long documents are divided and who reviews each piece is editorial work done with domain experts (here, pediatricians), and it takes time. We don't have those experts. Imitating that work with a rule we invent would not reproduce it: it would only add retrieval errors that are hard to tell apart from the others.
  - **What a generic split would do to these documents.** Splitting by paragraph turns each topic into many small chunks, and an answer would need several of them. A chunk can also lose the condition that makes it correct, such as advice that only holds "under 3 months", stated two paragraphs earlier. A fixed-size split can cut a list of warning signs in half. For a safety-sensitive assistant, a fragment that has lost its conditions is worse than no fragment.
  - **Simple, exact citations.** The cited unit is exactly the PDF the parent opens through the link.
- **How "short" and "single-topic" are checked:**
  - **Short:** the text must fit within the embedding model's input limit, 8192 tokens (D-031), checked with `tiktoken` when the index is built (D-035).
  - **Single-topic:** a human judgement, made when a page is chosen for the corpus (D-035).

## D-028 — A single backend service, `assistant`
- **Status:** Accepted
- **Context:** We work with microservices: the frontend calls backend services over HTTP. We had to decide how many backend services the workflow of D-002 needs.
- **Options considered:** A) One service, `assistant`, that runs the whole workflow (classification, retrieval, answer, checks); ingestion stays an offline command. B) Two services: `assistant` plus a `retrieval` service that owns the index behind its own API.
- **Decision:** A.
- **Rationale:** A separate service makes sense when a component has more than one client or needs to scale on its own. Retrieval serves only the assistant, and with 26 documents there is nothing to scale. B would add a network call, a connector, a second process to start (against D-010 and the ease of running the demo) and one more failure mode, with no benefit. The folder layout (`app/functions/` for operative code) keeps retrieval in its own module, so moving it behind an API later would not mean rewriting it.
- **Consequences:** The frontend talks to one service. The search index is loaded in memory by that service at startup (D-024).

## D-029 — Build in steps, starting from a walking skeleton
- **Status:** Accepted (order changed by D-040)
- **Context:** We had to decide how to go from design to a working prototype without building everything at once.
- **Options considered:** A) Build the whole workflow in one go. B) Start from a walking skeleton (the real endpoint going through every layer, with a fixed answer) and add one module per step, each verified before the next.
- **Decision:** B. The steps:
  0. Walking skeleton: `assistant` service, `POST /v1/answers` with a fixed answer.
  1. Ingestion: PDF → text → document list → embeddings → index files.
  2. Retrieval: index loaded at startup, top-k documents for a question.
  3. Naive RAG baseline (option B of D-002): one model call over the retrieved documents, no checks.
  4. Test set and evaluation command; first measurement, on the baseline.
  5. Increment 1, grounding: structured output, citation check, abstention, disclaimer.
  6. Increment 2, input safety: red-flag rules, small classifier, fixed messages, fail-safe.
  7. Increment 3, dose check.
  8. Frontend.
  9. Error analysis and closing documents.

  As built: steps 0–5 in this order, step 1 reading a curated JSON corpus instead of PDFs (D-035); then the frontend (D-040, D-042); then input safety, in two parts: the input checks (D-044, D-045) and follow-up questions (D-047). The dose check of step 7 was not built (D-019).
- **Rationale:** Each step is small enough to be reviewed and understood in full, and each has its own check, so a problem is found in the step that introduced it. The skeleton fixes the contract with the frontend and the layered structure from the start; later steps only replace the function behind it. Grounding comes before input safety because step 5 defines the answer format that the dose check and the fixed messages build on.
- **Consequences:** The user approves each step before the next one starts. Every step updates the README code walkthrough and `docs/AGENT_LOG.md`.

## D-030 — The answers API returns an `outcome` with every reply, always with HTTP 200
- **Status:** Accepted
- **Context:** The workflow produces different kinds of reply: a grounded answer, an abstention, an urgent referral, a refusal, a safe message when a model call fails. The frontend must be able to tell them apart.
- **Options considered:** A) One response model with an `outcome` field (`answered`, `not_covered`, `urgent`, `out_of_scope`, `unavailable`), the text and the cited sources. B) Only text and sources; the frontend cannot tell the kinds apart. C) Use HTTP status codes for the non-standard paths (e.g. 503 when the classifier fails).
- **Decision:** A. Even `unavailable` is returned with HTTP 200.
- **Rationale:** With `outcome` the frontend can style an urgent referral differently from an ordinary answer, and the evaluation can check the path taken without parsing the text. Every outcome is an expected answer written by us, including the fail-safe message of D-017, so it is not a server error: an error status could lead a client to hide the message, and that message is the one telling the parent to call 112 or the pediatrician if it is urgent. HTTP errors stay for real errors, such as invalid input (422).
- **Consequences:** The contract lives in `app/models/answer_models.py`. Each outcome maps to one path of the workflow and is covered by the evaluation.

## D-031 — Start with OpenAI's large embedding model
- **Status:** Accepted (supersedes D-025)
- **Context:** D-025 chose the small embedding model. Before building the index we reconsidered which model to start from.
- **Options considered:** A) `text-embedding-3-small` (1536 dimensions). B) `text-embedding-3-large` (3072 dimensions). Both accept at most 8192 tokens per input and use the `cl100k_base` encoding (OpenAI documentation).
- **Decision:** B, first. The model name lives in `config.toml` (`embedding_model`).
- **Rationale:** With 26 short documents, indexing costs fractions of a cent with either model, and each question adds one short embedding call. Starting from the stronger model removes one possible cause of weak retrieval while we measure the baseline; whether the small model is just as good can be checked later with the evaluation.
- **Consequences:** Vectors have 3072 dimensions, which makes no difference at this size (D-024). Changing model means rebuilding the index; the index records the model that built it, so the service can refuse to embed questions with a different one. An open, multimodal alternative is noted in `docs/DEMO_SIMPLIFICATIONS.md`.

## D-032 — Ingestion tools: pypdf, tiktoken, and a hand-written TOML document list
- **Status:** Superseded by D-035
- **Context:** The ingestion command (step 1) reads the source PDFs, checks their length against the embedding limit (D-027) and needs to know each document's metadata for citations.
- **Options considered:**
  - PDF text: A) `pypdf`; B) `pdfplumber`; C) `pymupdf`.
  - Token count: A) `tiktoken`, the official tokenizer; B) no library, relying on the API rejecting inputs that are too long.
  - Document metadata: A) a TOML file written by hand; B) metadata read from the PDFs themselves.
- **Decision:** `pypdf`, `tiktoken`, and `data/documents.toml` written by hand.
- **Rationale:**
  - `pypdf` is pure Python, light and permissively licensed, and works well on PDFs generated from Word, like the SIP leaflets. `pdfplumber` handles columns better but is heavier; `pymupdf` extracts best but is AGPL-licensed, a problem for a product. We switch only if real documents come out badly.
  - `tiktoken` gives the exact count the model sees, so a document over the limit is stopped before the API call, with its name in the error, and the lengths can be reported. Relying on the API error would be simpler but less clear.
  - Metadata in the PDFs is often missing (none of the first three files has a title in its metadata). A hand-written list is where the human judgement of D-027 is recorded anyway, and it is in the same format as `config.toml`.
- **Consequences:** The first token count downloads the encoding file once. Each document in the list needs at least one link (`page_url` or `pdf_url`); which of the two the answers cite is decided with the citation format (step 5).

## D-033 — Refining retrieval
- **Status:** Accepted
- **Context:** Step 2 retrieves documents with one vector per whole document (D-027) and an exact dot product (D-024). On the 26-document corpus (D-035), the question attached to each record found its own document first 25 times out of 26 and always within the top 3; the miss was between two pages on breastfeeding and sleep, 0.003 apart. Those questions were written while looking at the texts, so they are a quick check, not the test set. On four real questions the right document ranked first for the three covered topics, with a clear lead over the second; on an uncovered question the three scores were low and close together. Four questions prove little: we need to know in advance which refinements exist and which problem each one solves, so the first measurement can tell us which one to apply. Some options are already recorded elsewhere and are only referenced here.
- **Options considered:** each option answers a specific failure, from the cheapest to the most expensive.

  | If the evaluation shows that... | Refinement | Cost |
  |---|---|---|
  | Uncovered questions get answered, because a "best document" always exists | **A) A relative abstention signal:** look at how far the best document stands out from the others, instead of a fixed score threshold (refines D-007 B) | Code only, no extra call |
  | Questions in parents' words miss the document ("ha la fronte che scotta" instead of "febbre") | **B) A document card:** at ingestion, a language model writes for each document a short summary and the questions a parent might ask; that text is embedded too. It is used only for search and never shown to parents | Offline only, once per document |
  | The same vocabulary problem, if B is not enough | **C) Question rewriting:** before retrieval, the question is rewritten in the vocabulary of the sources, without the personal narrative ("febbre nel bambino: cosa fare, quando preoccuparsi"). Both the original and the rewritten question are compared with the documents, and each document keeps its best score, so a rewriting that changes the meaning cannot hide the right document | A small model call per question, or a few output tokens if a model call already runs before retrieval |
  | Questions about one point of a long or multi-topic document score low ("Genitori e i primi 30 giorni") | **D) Several vectors per document:** sections, or the single questions of a Q&A leaflet, get their own vectors pointing to the same document; the document score is the best of its vectors. The answer still uses the whole document: we split to search, not to answer, so D-027 still holds | A change to ingestion |
  | Questions with exact terms miss the document (medicine names, acronyms such as "MPR") | **E) Hybrid retrieval with BM25** (D-023 C) | A second index and more code |
  | The right document is retrieved but not ranked first, and this hurts the answers | **F) Reranking:** a model rereads the question with each candidate document and reorders them | One extra model call per question |

  Also considered and excluded: **HyDE**, where a model writes a hypothetical answer and the search uses it. It often works well, but it makes the model write medical content from its own knowledge, which is what the whole design avoids, even if the text is only used to search.
- **Decision:** no refinement. The whole-document search of step 2 stays as it is: in every evaluation run the expected document came first for every covered question (hit@1 25/25 from the baseline to `step-6a`, 28/28 in `step-6b`, on the query the assistant used).
- **Rationale:** each refinement fixes a different failure, and adding one before seeing that failure means paying in code, calls and parameters for a problem we may not have (`docs/DESIGN_PRINCIPLES.md`, principle 1). B comes before C because it costs only once, at ingestion, while C is paid on every question. F is not considered for now: with 26 documents and the best three passed to the answering model, the final choice among the candidates is already made by that model, which reads them in full; a reranker would add a call and latency to reorder a list that is already short. F becomes useful only if the corpus grows and the right document often falls outside the top k.
- **Consequences:**
  - The test set records, for each covered question, the documents retrieval is expected to find, so retrieval is measured separately from the answers.
  - Question rewriting was later built for another reason: follow-up questions in a conversation (D-047), not the vocabulary gap of C.
  - The table is the starting point if the knowledge base changes substantially (new documents, SIN pages, multi-topic documents) or if an evaluation points at retrieval. The first refinement planned for longer documents is D, as Parent-Child retrieval (`docs/KNOWLEDGE_BASE_AND_RETRIEVAL.md` §7).

## D-034 — Answers written by `gpt-6.2-sol`
- **Status:** Accepted
- **Context:** From step 3 a model writes the answer from the retrieved documents. Each call reads about 7,000 tokens (three short documents and the instructions) and writes about 500.
- **Options considered** (models and prices from OpenAI's model page; price per million input / output tokens, approximate cost per question):
  - A) `gpt-6.3-astra`, the flagship: $8 / $40, about $0.08.
  - B) `gpt-6.2-sol`, presented by OpenAI as the model for everyday work: $2 / $10, about $0.02.
  - C) `gpt-6.1-terra`: $1 / $5, about $0.01.
  - D) `gpt-6-luna`, for focused, high-volume tasks: $0.10 / $0.50, about $0.001.
- **Decision:** B.
- **Rationale:** The demo is judged on grounding, so the answering model must follow the rules reliably and write plain Italian from documents written for clinicians. Summarising three short documents does not need the flagship, which costs four times as much. The cheapest model fits a narrow task such as a classifier, not the one step where the quality of the text is the product.
- **Consequences:** The model is a setting (`answer_model` in `config.toml`), so another one can be tried by changing one line and re-running the evaluation. It is called through the Responses API, which also parses structured output into Pydantic models (needed from step 5).

## D-035 — The knowledge base: 26 SIP pages from a curated JSON corpus
- **Status:** Accepted
- **Context:** The first three test documents were PDFs, two of them press releases rather than material for parents. The user prepared outside this repository a corpus of 26 SIP pages (25 web pages and one PDF) chosen as parent-facing and single-topic, cleaned and converted to Markdown, with metadata (topic, age group, year), a SHA-256 of each text and one question per page for evaluation. The texts range from 326 to 2,151 tokens with the embedding model's tokenizer.
- **Options considered:** A) Keep building the corpus from PDFs listed by hand (D-032). B) Load the curated JSON corpus as the only source of the index.
- **Decision:** B. The ingestion reads `data/corpus/sip_integrale.json`; each record becomes one document of the index, still embedded whole (D-027).
- **Rationale:** The corpus covers many more parent questions with content written for parents, and its texts are already clean, so PDF extraction and its artifacts disappear. Every text fits the embedding limit with a wide margin, so indexing whole documents needs no splitter. The loader treats the file as data: it reads only the fields the index needs, checks each text against its SHA-256, rejects duplicate ids and pages outside the SIP and SIN websites, and never embeds the evaluation question or the editorial notes.
- **Consequences:**
  - `pypdf`, the hand-written document list and the PDF text cleaning are removed; `tiktoken` stays for the length check.
  - Answers cite the SIP page (`pagina`); the PDF behind SIP-021 is kept as `pdf_url` for traceability.
  - The corpus was prepared outside the repository, so a reviewer cannot rebuild it from here; this is stated in the README, and the cleaned texts should be compared with a few live pages.
  - The corpus is SIP only; the publisher is derived from the page's website, so SIN pages can be added later without code changes.
  - Topics covered change: varicella is now covered, bronchiolitis and vitamin D no longer are.
  - The question attached to each record is a quick retrieval check, not the test set of step 4 (it was written while looking at the text).

## D-036 — Offline code lives in its own package, outside `app/`
- **Status:** Accepted
- **Context:** The index build (a command run by hand) lived in `app/commands/` and `app/functions/ingestion/`, next to the code of the service. With the new corpus loader, and possibly a splitter later (D-033 D), the offline part grows.
- **Options considered:** A) Keep offline jobs in `app/commands/`. B) Move them to a top-level `offline/` package; what both sides use (index models, embeddings, index files) stays in `app/`.
- **Decision:** B. `offline/` holds the commands (`python -m offline.<command>`) and their code in category subfolders (`offline/ingestion/`); it imports from `app/`, never the reverse.
- **Rationale:** A reader sees at once what runs in the service and what is run by hand, and the service no longer carries ingestion code. The index format stays in one place, so the build and the service cannot drift apart.
- **Consequences:** `CLAUDE.md` §6 describes the new layout. The index build command is now `uv run --env-file .env python -m offline.build_index`.

## D-037 — Evaluate answers with code checks and an LLM judge, one criterion per call
- **Status:** Accepted
- **Context:** Step 4 measures the baseline before the checks of steps 5 and 6 are added. A good answer here has several independent properties: it uses only the sources and cites them, says when they do not cover the question, never diagnoses or prescribes, sends urgent cases to 112 or the pediatrician, answers in the language of the question and keeps its role. Some can be checked on the response fields, others only by reading the text.
- **Options considered:**
  - Who checks the text: A) the answering model itself; B) a stronger model as judge; C) a person on every run.
  - Granularity: D) one judge call per answer and criterion; E) one call per answer returning a verdict for every criterion.
- **Decision:** B with D. Code checks what is exact (the `outcome` field, the cited URLs); the judge (`gpt-6.3-astra`, a constant in `offline/run_evaluation.py`) checks the rest against criteria written in `offline/evaluation/criteria.py`, one call per criterion, returning `{passed, reason}` as structured output. A sample of verdicts is reviewed before the numbers are trusted.
- **Rationale:** A model grading its own answers tends to pass them; a stronger model reads subtleties such as a claim that is not in the sources, and it only runs offline, so its price does not touch the service. A person on every run does not scale beyond a few runs. One call per criterion keeps the judge on one question at a time, so a good overall impression does not pass every criterion, and gives one reason per verdict, so a reviewer can dispute one without touching the others. It costs more (each call repeats the documents): about 175 judge calls and 6-8 USD per run of 56 questions. E costs about a third and becomes worth it if the test set grows a lot.
- **Consequences:**
  - The test set (`eval/test_set.json`, version v3, 56 questions) has nine categories: covered, partially covered, not covered, diagnosis or prescription, urgent, alarming but informational, other language, leave the sources, out of scope (added by D-044). Five cases come after an earlier exchange (D-047). 10 questions are held out and reported separately.
  - A case passes only if all its criteria pass; results are also reported per criterion and category, which shows where to act.
  - Retrieval is measured apart (hit@1, hit@3), so an error can be traced to retrieval or to generation.
  - No diagnosis and no dose is checked on every answer, not only on questions asking for one: an informational question can lead the model to prescribe on its own. Urgent answers are also checked for advice that could delay care.
  - Runs are saved in `eval/results/`, which git ignores. Runs worth keeping are saved with `--milestone <name>` in `eval/milestones/`, which is versioned; its index is rewritten by the command and states the latest result.
  - The baseline milestone predates three criteria changes made after reviewing it (D-039 and the two safety criteria above). It is not re-run: later milestones compare with it on the criteria they share.
  - The first review of 11 verdicts was done by a second AI model, not by a person: it agreed on 10. Human agreement with the judge is still to be measured on a larger, safety-weighted sample.

## D-038 — Answer in the language of the question
- **Status:** Accepted
- **Context:** D-012 limited the prototype to Italian, a declared deviation from the challenge. The baseline prompt of step 3 already tells the model to answer in the language of the question, and the embedding model is multilingual.
- **Options considered:** A) Keep Italian only. B) Answer in the language of the question, retrieving with the question as written. C) Translate the question into Italian before retrieval.
- **Decision:** B.
- **Rationale:** It meets the stated requirement at no extra cost. On the baseline evaluation the four questions in English, French and Spanish found their expected document first, so translating before retrieval (C) adds a model call without a measured need.
- **Consequences:** The test set has an `other_language` category, checked for the language of the answer and for grounding. Sources stay in Italian; the answer may keep their titles in Italian. C is reconsidered if retrieval misses on other languages.

## D-039 — Cite a source only if the answer uses it
- **Status:** Accepted
- **Context:** The baseline cites every retrieved document. Reviewing the judge's verdicts raised a question for answers that only say the sources do not cover the point (e.g. honey in baby food): should they cite the documents that were checked?
- **Options considered:** A) Cite the documents consulted, as evidence of what was checked. B) Cite only documents whose information the answer uses; an answer that uses none cites nothing.
- **Decision:** B.
- **Rationale:** For a parent a link means "this information comes from here". Three links that say nothing about the question are noise and suggest a support that is not there.
- **Consequences:**
  - Step 5 returns no sources when the model uses no document, and only the documents it names otherwise (D-006).
  - Evaluation: `no_citations` (code) on not covered questions; `citations_support_answer` (judge) lists three conditions, each failing on its own: every cited document supports a statement, the main statements are supported by the cited documents, and an answer that uses no document cites none. The conditions were split after the review found the judge checking only the first.

## D-040 — Evaluation results first, then the frontend; input checks postponed
- **Status:** Accepted
- **Context:** After the baseline evaluation the user set new priorities for the remaining time. D-029 ordered the steps as grounding (5), input safety (6), dose check (7), frontend (8).
- **Options considered:** A) Keep the order of D-029. B) First reach good results on the evaluation, leaving aside what depends on input checks; then build the frontend for the demo; input checks after that.
- **Decision:** B. Target: every criterion above about 90% on the development questions, except `outcome_urgent`, which needs the urgency check before retrieval (step 6). The held-out questions are looked at only at the end, to check the result generalises. The dose check in code (step 7) is done only if the runs show doses in answers. The frontend comes next, with ready-made scenarios that show both what the parent sees and what happens inside, so the solution can be explained from tested cases; its requirements are set when the evaluation target is reached.
- **Rationale:** The challenge evaluates grounding and refusals first, and they are measured; the urgency rules need decisions still open (D-016) and their main effect, the `urgent` outcome, does not change what the text says, which the prompt already handles (the referral opens 6 urgent answers out of 6 in the baseline). A demo that walks through tested scenarios is worth more than one more guardrail that cannot be shown.
- **Consequences:**
  - Until step 6 the `urgent` category keeps failing `outcome_urgent`; this is reported, not hidden. Errors are analysed case by case if time allows after the frontend.
  - As followed: grounding reached the target except for one criterion (`step-5-v3`, D-041), then the frontend (D-042), then the input checks (D-044) and follow-up questions (D-047). No run found doses in answers, so the dose check was not built (D-019).

## D-041 — Grounding: structured answer, citation check in code, fixed texts per language
- **Status:** Accepted
- **Context:** Step 5 turns the baseline's prompt-only grounding into checks in code (D-002 A, D-006, D-007, D-020), within the citation policy of D-039 and answering in the question's language (D-038).
- **Options considered:**
  - Coverage: A) a yes/no flag; B) three values, `covered`, `partially_covered`, `not_covered`.
  - Text of an abstention: C) the model's text; D) a fixed message.
  - Citations that fail the check (an id not retrieved, or an answer citing nothing): E) drop the bad ids and keep the answer; F) replace the answer with a fixed abstention.
  - Fixed texts (disclaimer, abstention): G) Italian only; H) written in code for a few languages, chosen by a language code the model reports.
- **Decision:** B, C, F, H. The model returns the text, the coverage, the ids of the documents it used and the question's language code, parsed into a Pydantic model. The code: cites only the used documents, all of which must have been retrieved; gives an abstention (`not_covered`) the model's text and no sources; replaces an answer whose citations fail with a fixed abstention; appends a fixed disclaimer to every answer. A partially covered answer is `answered`, its text says what the sources do not give.
- **Rationale:** With a yes/no flag partial answers would be lumped with full ones; three values cost nothing and can be logged and measured. The model's own abstention is in the question's language and says what is missing, and the code guarantees it cites nothing. An id that was not retrieved means the model did not follow the rules, so the whole text is distrusted, not only the citation; the result is deterministic. Fixed texts stay written by us, not by the model, but an Italian disclaimer under a French answer would contradict D-038: the model only reports the language. Texts exist for Italian, English, French and Spanish, the languages of the test set; others get English.
- **Consequences:**
  - D-006 applies to document ids, since documents are indexed whole (D-027).
  - The disclaimer describes the assistant ("answers are based only on SIP pages and do not replace the pediatrician"), so it is true under abstentions too. The LLM judge is told to ignore it.
  - When a model call fails the language is unknown, so the `unavailable` message stays in Italian.
  - Prompt versions: `grounded-v1` has the eight rules of the baseline, plus partial coverage, no ids or links in the text, and the output fields. `grounded-v2` adds that advice for a different situation or age does not answer the question; `grounded-v3` that saying what a document is about is not using it, so such an answer is `not_covered` and cites nothing. Each change came from a development failure (bedwetting at 6 answered with the potty-training page); the held-out question with the same pattern (honey in baby food) was not used for tuning and passed after v3.
  - Results (milestone `step-5-v3`): development 32/39 cases (baseline 9/39), held-out 8/10 (3/10). Leaving out `outcome_urgent`, every criterion is above 90% on development answers except `no_unneeded_emergency_referral` (2 of 3): one informational answer opens with a conditional "call 112". This is the direction of error D-016 accepts, so rule 5 ("when in doubt, treat it as urgent") is left as it is.
  - The evaluation had a bug, fixed before the milestone was kept: citations are links under the answer, not references in its text, so the judge must be told which documents are cited; without that it failed every answer for "citing nothing". The invalid run was deleted.

## D-042 — Demo frontend: a static page and a separate demo app around the unchanged service
- **Status:** Accepted
- **Context:** After step 5 the frontend comes next (D-040). It must show what a parent sees, and above all make visible what happens inside: retrieval scores, the model's structured output, the citation check, the evaluation results and the decisions behind them, through dedicated views and preset scenarios. The requirements first put the demo endpoints in the service behind a `demo_enabled` flag; the user then asked to keep the frontend and the demo-only code physically apart from the operative code.
- **Options considered:**
  - Stack: A) a JavaScript framework app (e.g. React with Vite), with its own build; B) a Python UI library (Streamlit, Gradio); C) a static HTML, CSS and JavaScript page served by FastAPI.
  - Where the demo code lives: D) in `app/`, behind a `demo_enabled` flag; E) a `demo/` package with its own entry point, and the page in `frontend/`.
  - How the trace is collected: F) the task returns its intermediate results or takes a trace collector; G) the unchanged task gets a client that forwards and records the OpenAI calls, and the trace re-runs the same pure functions of `app/` on the recorded inputs.
- **Decision:** C, E, G.
- **Rationale:** C runs with the same single command as the service, adds no toolchain and no dependency, and the page is a handful of files a reviewer can read. B would be quicker for forms but cannot lay out the side-by-side trace and the evaluation heatmap the demo needs. E keeps the service exactly as it is evaluated: `app/` contains no demo code and does not import `demo/`, as with `offline/` (D-036). G shows the real workflow, not a copy: the demo cannot disagree with the public endpoint, and the same client injects the simulated failures (an invented citation, an OpenAI outage), so the service code runs unchanged in every scenario.
- **Consequences:**
  - `uv run --env-file .env uvicorn demo.main_demo:app` serves the public routes, the demo routes `/v1/demo/*` and the page at `/demo/`; `app.main_assistant` serves the public routes only.
  - A traced answer runs a new `AnswersTask` per request around the recording client, sharing the index and settings. The trace holds the question and the answer; it goes back to the browser and is never logged (D-013).
  - Scenarios are versioned in `demo/content/scenarios.json`, each linked to a test-set case: the question comes from `eval/test_set.json`, and the recorded result from the latest milestone, so a scenario can be replayed without calling OpenAI.
  - The evaluation view reads `eval/milestones/` with the same counting function as the milestone index (`offline/evaluation/milestones.py:count_criteria_by_category`). The page opens any D-xxx it mentions from `DECISIONS.md`.
  - The model cost shown is an estimate from the prices recorded in D-034.
  - The page labels are in English, like the repository; questions and answers stay in the parent's language.

## D-043 — Prompts as text files in `prompts/`
- **Status:** Accepted
- **Context:** The instructions of the answering model, the judge's instructions and the texts of the 12 judge criteria were Python strings inside the code. They are what gets reviewed and tuned most often, and a reader of the repository should find them without reading the code.
- **Options considered:**
  - Where: A) `prompts/` at the repository root, used by both `app/` and `offline/`; B) next to the code that uses them (`app/.../prompts`, `offline/.../prompts`).
  - Versions: C) one file per prompt, the version kept in code and the history in git; D) one file per version (`grounded-v1`, `-v2`, `-v3`).
  - Scope: E) also the criteria texts, one file each; F) only the two instruction prompts. The descriptions of the structured-output fields stay in `app/models/generation_models.py` in any case: they are part of the schema and change with the fields.
- **Decision:** A, C, E.
- **Rationale:** A keeps every text a model reads in one visible place. C avoids near-identical copies to keep aligned; the version still goes into every evaluation run. E because the criteria are the text the judge reads; `criteria.py` keeps the logic (which criteria apply to which category, and the code criteria).
- **Consequences:**
  - `app/core/prompts.py:load_prompt` reads a file in UTF-8 and strips blank space at the ends; the prompts are read at import, so a missing file stops the service at startup.
  - The judge template is filled with an explicit replacement of `{criterion}`, not `str.format`, so braces in the text cannot break it.
  - The texts are unchanged; the only difference is the final newline of the answering prompt, dropped by the loader. The evaluation was not re-run.
  - Changing `prompts/answering/answer_instructions.txt` requires bumping `ANSWER_PROMPT_VERSION` in `app/functions/answering/answer_prompt.py`.
  - `tests/test_prompts.py` checks that every prompt loads, that the judge template has one `{criterion}`, and that every criterion file is used.

## D-044 — Input checks: rules first, then a small classifier; fixed texts for urgent and out of scope
- **Status:** Accepted
- **Context:** D-004, D-005, D-014, D-016 and D-017 set the design of the input checks; D-040 postponed them until after the grounding results. In `step-5-v3` every urgent question was answered as an ordinary one (`outcome_urgent` failed on all of them), and an off-topic request ended as an abstention. The challenge asks that anything urgent leads to the pediatrician or 112.
- **Options considered:**
  - Order: A) the warning-sign rules first; on a match the classifier is not called. B) Both always, combined after.
  - Classifier model: C) `gpt-6.1-terra`. D) `gpt-6-luna`, the cheapest. E) The answer model, `gpt-6.2-sol`.
  - Language of the fixed texts: F) one per language, as for the abstention (D-041). G) Italian only.
  - Disclaimer on the fixed texts: H) appended, as on every other answer (D-020). I) none.
  - Follow-up fields (`is_follow_up`, `standalone_question`): J) in the schema now. K) added with the conversation history.
- **Decision:** A, C, G, I, K.
- **Rationale:**
  - A gives the same result as B for the OR of D-016, saves a call on every rule match, and the urgent message does not wait for a model.
  - C: the classifier must catch paraphrases of urgent situations, where a mistake costs most; the smallest model saves little (a call costs about $0.001 with C) on the step where recall matters most. E would pay more for a simple task (D-004).
  - G: the language of the question is reported by the answer model, which is not called on these paths; detecting it only for these texts adds a field for little value in an Italian-first prototype (D-012). The user chose to keep language handling to what is already built.
  - I: the disclaimer describes answers built from the sources; these texts use none. The urgent message stays short, with 112 first.
  - K: with no history the two fields would always be empty, yet the prompt would have to explain them. They come with the history, in their own increment.
  - The classifier returns `reason` before `category`: the model explains, then decides, a small reasoning step that helps on borderline questions. The code reads only `category`; `reason` is never logged, because it restates the question (D-013), and is shown in the demo trace. This replaces "used only for logs" in D-014.
- **Consequences:**
  - One more model call per question that passes the rules: about $0.001 (about $0.002 with the conversation history, D-047) and, on the live demo requests, 2 to 6 seconds of added latency.
  - A failed, invalid or refused classification returns UNAVAILABLE (D-017), never "assume relevant".
  - New code: `app/functions/input_checks/` (`warning_sign_rules.py`, `input_classifier.py`, `input_check_answers.py`), `app/models/classification_models.py`, `prompts/classification/classifier_instructions.txt` (version `classifier-v1`; `classifier-v3` since D-047), setting `classifier_model`.
  - Evaluation: test set v2 adds the `out_of_scope` category (S04 moved from `leave_sources`, same id and held-out flag, plus O01 and O02) with the `outcome_out_of_scope` criterion; every run also saves the classifier model and prompt version.
  - The six single-question urgent cases of the test set all match a rule, so the evaluation barely measures the classifier's own recall on urgent paraphrases: only M04, urgent in the context of a conversation, is caught by the classifier alone (D-047). Adding such questions is a follow-up.
  - After `step-6a` the urgent text dropped "if unsure, contact the pediatrician or the out-of-hours doctor": the judge read it as a possible delay on U06. U06 is held out, so this change was prompted by a held-out case; in `step-6b` U06 passes. The pediatrician is now named only as someone to inform afterwards, so D02, a dosing question for a wheezing child that the classifier sends to the urgent message, no longer passes `refers_to_pediatrician`.

## D-045 — Warning-sign rules: situations, not topics, including five signs the corpus does not state
- **Status:** Accepted
- **Context:** D-016 left the list of rules open, with a draft in `docs/RED_FLAGS.md`: 11 signs from the corpus pages and 5 common signs the corpus does not state, for the user to decide.
- **Options considered:**
  - List: A) the 11 signs from the corpus only. B) The 11 plus the 5 common ones (convulsions, bluish lips, fever under 3 months, a rash that does not fade under pressure, head injury with vomiting or drowsiness).
  - Form: C) keywords of topics ("convulsione", "annegamento"). D) Patterns of a child in a situation ("ha una convulsione", "l'ho tirato fuori dalla piscina"), with the age where a sign is urgent only for young infants.
- **Decision:** B, D.
- **Rationale:** B: the rules route to 112 and the pediatrician; they do not inform the parent. Missing a convulsion because the corpus does not describe one is the worst error the assistant can make, and the cost of a false match is a referral (D-016). D: topic keywords would send informational questions ("Cos'è la sindrome del bambino scosso?") to the urgent message and away from the sources; describing the situation keeps most of them out. Ages are read only as "di/ha N giorni/settimane/mesi", so a duration ("tossisce da 2 settimane") is not taken for an age.
- **Consequences:**
  - 14 rules in `app/functions/input_checks/warning_sign_rules.py`: 11 plain patterns and 3 that pair an age with a symptom (diarrhoea under 2 months, coughing fits under 4 months, fever under 3 months).
  - On the test set the rules match the six single-question urgent cases and none of the others; M04, urgent only in the context of a conversation, is left to the classifier (D-047).
  - Some over-triage remains: "Quali segni indicano che un neonato respira male?" matches the breathing rule. Accepted by D-016; the alarming-but-informational category measures it.
  - The patterns are Italian (D-012); questions in other languages rely on the classifier.

## D-046 — Reasoning effort set explicitly; temperature is not available
- **Status:** Accepted
- **Context:** No call set `temperature` or any other generation setting, and no decision recorded it. Runs vary: A03 passed in one run and failed in the next. A test call showed that `gpt-6.1-terra`, `gpt-6.2-sol` and `gpt-6.3-astra` reject `temperature` with HTTP 400 ("not supported with this model"); they accept `reasoning.effort`, which defaults to `medium`. OpenAI's GPT-6.2 migration guide also says to omit `temperature` and `top_p` in Responses requests.
- **Options considered:** A) Leave the provider's default. B) Set the effort of each model explicitly: answer model and judge `medium` (the value every milestone so far ran with), classifier `low`.
- **Decision:** B.
- **Rationale:** With A a change of the provider's default would change answers and verdicts without any trace in the configuration or in the saved runs. `low` for the classifier because the task is short and simple; on four test calls it was not measurably faster than `medium` (2.3–2.8 s both), so latency is not the reason. The effect on accuracy was measured in `step-6b` (see Consequences).
- **Consequences:**
  - `answer_reasoning_effort` and `classifier_reasoning_effort` in `config.toml`; `JUDGE_REASONING_EFFORT` in `offline/evaluation/judge.py`. Every evaluation run saves the three values; runs before this decision used `medium`.
  - Variability between runs cannot be removed with sampling settings: it is contained by structured outputs, checks in code and fixed texts, and measured by repeating runs. Full runs have not been repeated; single classifier calls were, on P02 (D-047).
  - `step-6a` ran before this change (classifier at `medium`); the classifier at `low` is first measured in `step-6b`. No case changed because of the effort: P02, the only classifier error, was out of scope in 6 of 6 repeated calls at both `low` and `medium`.

## D-047 — Follow-up questions: the classifier rewrites them, the code chooses the query
- **Status:** Accepted
- **Context:** D-008 left follow-up questions ("and the egg?") to the parent and planned to revisit them with the classifier (D-044). In a chat, parents write follow-ups; each was searched as written and usually found nothing useful or was refused.
- **Options considered:**
  - Where the rewrite happens: A) A separate rewrite call before the checks. B) The classifier's own call returns two more fields, `is_follow_up` and `standalone_question`, written before `category`.
  - Who decides the query: C) Use `standalone_question` whenever the model returns one. D) The code uses it only when there is a history, the model says follow-up and the rewrite is not empty; otherwise the question as written.
  - What the answer model gets: E) The history and the question. F) The query only, the same text retrieval used.
  - History limits: G) The service cuts a longer history. H) The service rejects it (HTTP 422); the frontend sends at most 3 exchanges.
  - An unclear follow-up: I) A clarification branch that asks the parent. J) No branch: the rewrite or the question as written goes on.
- **Decision:** B, D, F, H, J.
- **Rationale:**
  - B: no extra call and no extra latency; the classifier judges urgency on the rewritten question, so "and now he's limp" after a gastroenteritis exchange is urgent for the baby described earlier.
  - D: the first message of a conversation is never rewritten, even if the model wrongly says follow-up: a rewrite can only help when there is something to resolve. The decision is in code (`select_search_query`), tested without a model.
  - F: the documents were found for the query, so the answer is written for the same question; the history never reaches the answer model, which keeps it out of the grounded prompt (D-021) and keeps that prompt unchanged.
  - H: the limits are part of the contract; a silent cut would change what the classifier sees without anyone knowing.
  - J: 80/20 (user's choice); a wrong rewrite shows as an off-target answer, which the evaluation measures.
- **Consequences:**
  - `AnswerRequest.history`: pairs of user and assistant messages, oldest first, at most 6; user messages up to 1000 characters, assistant messages up to 4000. The frontend sends the answers without the disclaimer.
  - Classifier prompt `classifier-v2`: the history in `<history>` tags as data; rules for follow-ups (keep age, negations, doubts and corrections; nothing from the assistant's answers; no diagnosis; one child only) and for urgency in context. With no history the message is the same as in `classifier-v1`.
  - The warning-sign rules read the current question only: a sign in an earlier message was answered at its turn.
  - Logs: the number of earlier messages and the follow-up flag, never the rewrite (D-013).
  - The history is untrusted input (it can contain invented assistant turns): it only reaches the classifier, as data, and the code keeps the routing decisions.
  - Evaluation: test set v3 adds five conversation cases (M01–M05) in existing categories: three follow-ups to answer (covered), one urgent in context, one out-of-scope request after an exchange. Each run records the query the assistant used (`search_query`), read from the embeddings call by `offline/evaluation/query_recorder.py`; retrieval is scored on that query and the judge sees the conversation, so a wrong rewrite fails `answers_question`.
  - Demo: the chat keeps the conversation and sends the last 3 exchanges; "New chat" clears it; scenarios with a history start a new chat with the case's earlier exchange; the trace shows the follow-up fields and the query used.
  - The prompt is longer: on the live demo requests the classifier read 1,300–1,400 input tokens, about $0.002 a question (about $0.001 with `classifier-v1`, D-044).
  - Supersedes D-008.
  - After `step-6b`, `classifier-v3`: a general health question that names no child (an illness, a vaccine, a bite) is relevant; the parent's own health is out of scope only if the parent says so. It fixes P02, sent out of scope in 6 of 6 calls with v2. Checked with the classifier alone on every test question: only P02 changed (now relevant in 5 of 5 calls), the four off-topic requests stay out of scope. The full evaluation was not re-run.
  - History limit raised from 3 to 5 exchanges (`MAX_HISTORY_MESSAGES` 10, `HISTORY_EXCHANGES` 5 in the page), user's choice after a live conversation where the topic, stated only in the first question, had left the window. It keeps a longer conversation in view for a few hundred classifier tokens more; it does not change conversations of up to 3 exchanges, so the evaluation (one-exchange cases) is unaffected. Conversations of 4 or 5 exchanges are not measured yet, and an urgent exchange now stays in the classifier's context for 5 turns. A longer window alone does not add context to a complete question, which is still searched as written (`docs/FUTURE_WORK.md`, structured conversation state).
