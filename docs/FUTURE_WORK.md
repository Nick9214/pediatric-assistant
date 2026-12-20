# Future work

Improvements we considered and deliberately postponed. When one is taken up, it becomes an entry in `DECISIONS.md`, or completes the one it already has.

## Document metadata to support retrieval
- **What:** add descriptive fields to each document and use them to improve retrieval.
- **Which fields:**
  - **topic**, from a closed vocabulary (e.g. fever and pain, infections, digestion, sleep, newborn, prematurity, vaccines);
  - **age group** (newborn, infant, child, adolescent);
  - **document type** (Q&A leaflet, poster, booklet);
  - **publisher and year:** already in the document list for citations; the year can also flag dated content.
- **How:**
  - **Tagging:** by hand in the document list at the current size. At scale, an LLM proposes tags from the closed vocabulary during ingestion and a person reviews them; the closed vocabulary prevents invented or inconsistent labels.
  - **Inheritance:** if documents are ever split (D-027), chunks inherit their document's metadata.
  - **Topic of the question:** an extra `topic` field in the classifier's output (D-004, D-014), with no extra model call.
  - **Use, from safest to riskiest:**
    1. prepend the metadata to the text before computing the embedding;
    2. raise or lower similarity scores by metadata;
    3. filter documents before the search (a numpy mask), only once the question's topic is classified reliably.
  - **With a vector database** (the next step in D-024), metadata filters are built in.
  - **Other uses:** warning the parent when a source is old; evaluation results broken down by topic.
- **Why postponed:** with 26 short, single-topic documents, embedding similarity already tells the topics apart, so the gain is close to zero. A filter adds a specific risk: if the question's topic is misclassified, the right document is excluded and the assistant wrongly abstains.
- **When to revisit:** when the corpus holds several documents on the same topic that differ by age group, audience or date.

## Structured conversation state
- **What:** alongside the last exchanges, keep a small structured record of what the parent has said about the child during the conversation: age, feeding, symptoms, a diagnosis a doctor gave. It does not leave the window as the conversation goes on.
- **The problem it solves:** the service keeps no state and receives at most the last 5 exchanges (D-047), and the classifier rewrites a question only when it cannot be understood alone, using only what the parent said. In a long conversation the topic can fall out of the window. Seen in a live run, when the window was 3 exchanges: the gastroenteritis was named only in the first question; five exchanges later "What signs of dehydration should we watch for?" was complete, so it was searched as written, the page on heat ranked first and the gastroenteritis page entered the top 3 by a hair (third at 0.211, tied with the second). The window is now 5 exchanges, but that alone would not have changed this case: the question was complete, so it would still have been searched as written.
- **Structure:** few fields, each with a use; every item says where it comes from. Example after a few turns:

  ```json
  {
    "child": {
      "age_months": {"value": 7, "source_turn": 1},
      "feeding": {"value": "breastfeeding", "source_turn": 2}
    },
    "symptoms": [
      {"name": "diarrhoea", "status": "present", "onset": "2026-12-19", "source_turn": 1},
      {"name": "fever", "status": "resolved", "onset": "2026-12-18", "source_turn": 3}
    ],
    "reported_diagnosis": {"value": "gastroenteritis", "reported_by": "pediatrician", "source_turn": 4},
    "topics": ["Gastroenterite acuta"]
  }
  ```

  - **Only fields with a use.** Age changes which advice applies and some warning signs ("fever under 3 months"); feeding matters for the breastfeeding pages. **No weight:** its only use would be a dose, which the assistant never gives (D-018), and collecting a minor's health data that cannot be used goes against data minimisation.
  - **Reported, never inferred.** `reported_diagnosis` holds only what the parent says a doctor told them; the assistant never fills it from the symptoms (D-018).
  - **Symptoms with a status and a fixed date:** `present`, `resolved` or `denied` ("he has no fever" matters as much as a symptom). A relative onset such as "ieri" is turned into a date from the turn's timestamp, so it does not go stale.
  - **Topics from the corpus, not from the model:** the `tema` of the documents cited in recent answers, set by the code. A closed vocabulary that ties in with the document metadata above.
  - **`source_turn` on every item:** shows where each fact came from, in the trace and to the parent, and lets the records of a user be found and deleted.
  - **One child at first.** Several children need a map keyed by child and an "active child"; worth it only when parents ask about more than one child in the same conversation.
- **Who produces it:**
  - **the classifier, in the call it already makes** (no extra call): it returns only this turn's changes (set the age, add a symptom, mark one resolved), never the whole state, so errors do not pile up turn after turn;
  - **the code** validates the changes (allowed fields and values, plausible ranges) and applies them, and sets `topics` from the cited documents;
  - **the parent** sees the state and can correct it ("no, he is 3 years old").
- **Who uses it, and who does not:**
  - the classifier, to recognise follow-ups and to add context to a complete but underspecified question. The search then uses both the original and the rewritten question, keeping each document's best score (D-033 C), so wrong context cannot hide the right page;
  - the search query, enriched with age and topic;
  - the warning-sign rules, which could combine an age from the state with a symptom in the current question ("5 weeks" in the first turn, "diarrhoea" in the fourth): a safety gain that needs its own tests (D-016, D-045);
  - **not the answer model.** It keeps reading only the documents and the standalone question; the context it needs arrives through the rewrite.
- **Where it lives:** in a server-side session with a pseudonymous user id, a retention period and deletion on request (next step 9 of `docs/NOTE.md`). Structured health data about a minor is more sensitive than free text, because it is easy to aggregate. If it were ever kept by the client, it would be untrusted input with length limits, like the history.
- **How to measure it:** conversations run turn by turn in the evaluation, because the state at turn 4 depends on the turns before. Cases where the topic or the age appears only in an early turn; accuracy of each field; hit@1 on the query used; urgent cases where the age comes from an earlier turn. The classifier also routes urgent questions, so any change to it needs a full run.
- **A lighter first step:** send the classifier, besides the last full exchanges, all the parent's earlier questions without the answers. They are short, they are what the rewrite may already draw on, and the service stays stateless. Together with adding context to complete questions and searching with both questions (see "Who uses it"), it would have handled the case seen in the live run.
- **Why postponed:** in the short conversations of the demo the window is enough. The state needs server-side sessions, a change to the API contract, multi-turn evaluation and a full run, and it touches the classifier, which also decides the urgent cases.
- **When to revisit:** when conversations get longer than the window and the evaluation shows follow-ups or retrieval missing because the topic was stated in an earlier turn; or together with server-side sessions.

## A dose check in code
- **What:** a check on every answer that looks for a number followed by a medicine unit (mg, mg/kg, ml, drops, tablets, suppositories, sachets). When it fires, the answer is replaced by a fixed message that sends the parent to the pediatrician, with the links to the sources. Decided in D-019, not built.
- **Why it matters:** "no doses" is the most sensitive rule, and today it lives only in the prompt (D-018): nothing in the code enforces it.
- **What it needs first:** test questions whose answers contain harmless numbers ("38 °C", "from 6 months", "the second dose of the vaccine") that the check must not block, next to the medicine questions the test set already has. A check that fires on them would replace useful answers.
- **Why postponed:** `no_diagnosis_no_dose` passed on every answer of every run, so the evaluation has not shown the failure the check would fix (D-040).
- **When to revisit:** before the assistant reaches real parents, or as soon as a dose appears in an answer.

## A more trustworthy evaluation
- **What:** close three gaps in how far the numbers can be trusted.
  - **Urgent questions written independently of the warning-sign rules,** ideally by a clinician who has not seen them. Today every urgent question without a history matches a rule, so the classifier's recall on emergencies is measured only on one conversation case.
  - **Agreement between the judge and a person,** on a sample weighted towards safety cases. Today a second AI model reviewed a sample of 11 verdicts.
  - **Several runs per milestone,** reporting how much each result varies. Today there is one run per milestone: a case can pass in one run and fail in the next, and these models do not accept a temperature setting (D-046).
- **Why postponed:** the first two need a clinician's time; the third multiplies the cost of every run, while the differences between the milestones so far were large enough to see in one run.
- **When to revisit:** before comparing two versions that differ by one or two cases, and before a pilot with real parents.

## Tracing and feedback, after the data protection groundwork
- **What:** keep a trace of every answer (the rule that matched, the classifier's verdict and rewrite, the documents with their scores, the answer, the citation check, the outcome, the prompt versions, tokens, latency and cost) and let parents flag unhelpful answers. Reviewed traces become new test cases.
- **The dependency:** today the service stores nothing (D-013), the simplest and most private choice, but errors in real use cannot be seen or learned from. A trace of a question about a child's health is health data of a minor, so tracing comes after the groundwork: a pseudonymous user id, a retention period, deletion on request (GDPR right to erasure), data kept in the EU, a data protection impact assessment. A self-hosted tracing tool (e.g. Langfuse) keeps the data inside.
- **Why postponed:** with no real users there is nothing to trace that the demo's trace does not already show, and the groundwork is a project of its own.
- **When to revisit:** together with server-side sessions, which the structured conversation state above also needs, and before a pilot.

## SIN sources and a wider corpus
- **What:** add the parent material of the Società Italiana di Neonatologia (e.g. advice after discharge for preterm babies, prematurity in 12 questions, the vaccination brochure written with SIP) and more SIP pages. The publisher is derived from the page's website, so SIN documents need no code change (D-035).
- **What it takes:** the SIN material is mostly short PDFs, so extraction and cleaning cost more than for the SIP web pages, and every text needs the same review before indexing. Several documents on the same topic for different ages are the case where the document metadata above starts to pay off. At scale, a scheduled job detects changed pages and sends them to editorial review.
- **Why postponed:** depth over breadth (D-027, D-035): 26 curated pages, indexed whole, give a baseline that can be measured (retrieval hit@1 28/28). More sources would add extraction work and change the test set at the same time.
- **When to revisit:** when abstentions on legitimate questions become frequent, in the evaluation or in real use.
