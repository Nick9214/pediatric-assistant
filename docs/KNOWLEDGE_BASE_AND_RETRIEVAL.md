# Knowledge base and retrieval: why they are built this way

This document explains the reasoning behind the offline part (the knowledge base, built once by a command) and the search that runs on every question. How to build the index is in the [README, §4](../README.md#4-setup--run); the code is walked through in [`CODE_WALKTHROUGH.md`](CODE_WALKTHROUGH.md#building-the-index-end-to-end). The decisions are in [`DECISIONS.md`](../DECISIONS.md): D-003, D-011, D-023, D-024, D-027, D-031, D-033, D-035, D-036.

## 1. A local, curated index, not the web at question time (D-003)

The content is downloaded, cleaned and indexed once, and every question searches only that copy. Real-time search on the SIN and SIP websites was considered and excluded:

- **Real time does not remove the index, it rents someone else's.** A search engine is fast because it has already indexed the web, with a ranking we do not control.
- **The quality of the candidate pages matters more than the domain filter.** The same sites publish press releases, congress pages and material for clinicians. A hand-picked list means the assistant reads only what was written for parents.
- **Abstaining is only reliable on a closed set** (the main reason). "Not covered" has a clear meaning: it is not in the pages we chose. On the web a "best result" always exists, and "nothing found" may just mean the search went wrong.
- **The evaluation must be reproducible:** the same question finds the same documents on every run.
- **Problems show up at ingestion,** where someone can look at them (blocked pages, changed layouts), not in front of a worried parent.
- **No work repeated per question:** download, cleaning and embeddings are paid once.

Exploring the sources ([`SOURCES.md`](SOURCES.md)) also set two limits. The SIP site blocks automated clients and its robots.txt excludes the PDFs: we do not get around that by disguising the client. Neither site grants a licence to reuse its content, so the corpus and the index stay out of the repository and are sent privately to the reviewers as an archive (D-011).

## 2. The corpus: 26 SIP pages (D-035)

The knowledge base is a JSON file prepared outside the repository: 25 SIP web pages and one PDF, chosen as written for parents and about a single topic, cleaned into Markdown, with topic, age group and year. Each text comes with its SHA-256.

The loader treats the file as data:
- it reads only the fields the index needs;
- it checks every text against its SHA-256 and rejects duplicate ids;
- it derives the publisher from the page's website and accepts only SIP and SIN, so SIN pages can be added without code changes;
- it never embeds the evaluation question attached to each record, nor the editorial notes.

The corpus is SIP only: SIN content for parents is almost all in PDFs about prematurity, and adding it is a next step.

## 3. Whole documents, no chunks (D-027)

Each document is indexed whole: one document, one vector, one citation. This is the choice most worth explaining, because chunking is the default in RAG tutorials.

- **A real knowledge base is curated, not split by a rule.** In a product, how documents are divided is editorial work done with pediatricians. Imitating it with a rule we invent does not reproduce it; it only adds retrieval errors that are hard to tell from the others.
- **A generic split hurts this kind of content.** A chunk can lose the condition that makes it correct ("only under 3 months", stated two paragraphs earlier); a fixed-size split can cut a list of warning signs in half. For a safety-sensitive assistant, a fragment that has lost its conditions is worse than no fragment.
- **Citations are exact:** the cited unit is the page the parent opens.

The two conditions are checked differently:
- **Short** is checked in code: every text must fit the embedding model's input limit, otherwise the build stops with an error. The 26 texts range from 326 to 2,151 tokens, far below the 8,192 limit, so no splitter is needed.
- **Single-topic** is a human judgement, made when a page is chosen.

If documents ever need splitting, the idea is to **split to search, not to answer** (§7).

## 4. The index

- **Embeddings with `text-embedding-3-large`** (D-023, D-031). Parents do not use the pages' words: "ha la fronte che scotta" must find the page about fever. Embeddings handle that vocabulary gap with very little code; keyword search (BM25) is better on exact terms such as medicine names and is kept as an option (§6, E). The large model was chosen first: on a few dozen documents it costs fractions of a cent, and it removes one possible cause of weak retrieval while measuring; whether the small one is just as good can be checked later with the evaluation. An open model such as EmbeddingGemma 2 is the production alternative ([`DEMO_SIMPLIFICATIONS.md`](DEMO_SIMPLIFICATIONS.md)).
- **In memory, with numpy** (D-024). A JSON file with the documents and a numpy file with one vector per row, loaded at startup; the vectors have length 1, so a dot product is the cosine similarity. On a handful of vectors this answers in microseconds, needs no infrastructure and fits in a few readable lines. A database running as a service would mean installing Docker before seeing a single answer. Size alone will not reopen the choice; metadata filters or updating the index without rebuilding it would.
- **A robust build.** Every check runs before the call to OpenAI, so a wrong document costs nothing and never leaves half an index. All embeddings are requested in one call and re-ordered by the index the API returns.
- **Offline code lives apart** (D-036). The build command and the corpus loader are in `offline/`; the index format stays in `app/`, because it is the contract between the two sides. `offline/` imports from `app/`, never the reverse, so the build and the service cannot drift apart.

## 5. Retrieval

- **The service refuses to start** if the index is missing or was built with a different embedding model than the one configured. Vectors from different models give meaningless scores with no visible error.
- **For each question:** one embedding, an exact dot product with every document, the best three to the answer model.
- **The query is not always the question.** For a follow-up ("e a 8 mesi?") the classifier rewrites it as a standalone question and the code searches with that (D-047); otherwise the question is searched as written.
- **First signals.** Different documents of the same domain are already 0.48–0.67 similar to each other, so a fixed score threshold would have to be calibrated on real data, not set by eye. On the first questions the right document led the second by 0.15–0.2, while an uncovered question got low, flat scores: a hint that the gap between the first documents may be a better abstention signal than an absolute score. Abstention is decided today by the answer model's coverage flag plus the citation check (D-041), not by a threshold.

## 6. Refinements, chosen only after measuring (D-033)

Each refinement fixes a different failure. Adding one before seeing that failure means paying in code, calls and parameters for a problem we may not have. The table was written before the first measurement, so the measurement could pick the row.

| If the evaluation shows that… | Refinement | Cost |
|---|---|---|
| Uncovered questions get answered, because a best document always exists | **A)** A relative abstention signal: how far the best document stands out | Code only |
| Questions in parents' words miss the document | **B)** A document card: a summary and typical questions written at ingestion, used only for search | Offline, once |
| The same, if B is not enough | **C)** Rewriting the question in the sources' vocabulary; original and rewrite both searched, best score kept | Per question |
| Questions about one point of a long or multi-topic document score low | **D)** Several vectors per document: **Parent-Child** (below) | A change to ingestion |
| Questions with exact terms (medicine names, acronyms) miss the document | **E)** Hybrid search with BM25 | A second index |
| The right document is found but not first, and the answers suffer | **F)** Reranking. Not for now: with 26 documents and three passed in full to the answer model, that model already makes the final choice | A call per question |

**Excluded: HyDE** (searching with a hypothetical answer written by the model). It often works, but it makes the model write medical content from its own knowledge, which the whole design avoids, even if the text is only used to search.

**Where it stands.** On the test set the expected document is first for every covered question, on the query the assistant actually used. The corpus questions found their own page first 25 times out of 26, the miss being two breastfeeding-and-sleep pages 0.003 apart, but those questions were written looking at the texts, so they are optimistic. No failure in the table has shown up on this corpus, so no refinement was built; the table is the starting point when the knowledge base changes.

## 7. Next: Parent-Child retrieval (D-033 D)

The first refinement to build when the knowledge base grows with longer or multi-topic documents (SIN PDFs, booklets), which is where whole-document vectors get diluted.

**How it works:**
- each document (the parent) is split into children of about 500 tokens (600 at most), following its Markdown structure, with the document's title and topic prepended so a child keeps its context;
- each child gets a vector; a parent's score is the best score of its children;
- the top k is taken over distinct parents;
- **the answer model still reads the whole parent.**

It keeps D-027: the split is for searching only, so no answer is built from a fragment that has lost its conditions, and citations still point to the whole page.

**The agreed order:** whole documents first (done), then the evaluation (done), then Parent-Child, then the same questions again for a measured before/after comparison.

**Simplifications planned for the demo:**

| Element | Decision | Why it is enough |
|---|---|---|
| Overlap between children | None | The score is the best child and the answer uses the whole parent, so nothing is lost at a boundary |
| Splitting | Sections, then paragraphs, merging short pieces; a paragraph over the maximum is an error, not split token by token | Curated content rarely has such paragraphs, and an error makes a person look at it |
| Offsets in the text | None; a test checks that the children cover the parent's text | Children are never shown or cited |
| Atomic build, checksums, retries | None | The build is run by hand and is cheap to re-run |
| Context budget | Not checked in code | At most three parents of at most 2,151 tokens each |

An abstention threshold, if introduced with it, is calibrated on examples kept apart from the test set.

## 8. Open points

- **D-011:** what of the corpus can be shared if the repository goes public; for now it reaches the reviewers privately.
- The corpus was prepared outside the repository and cannot be rebuilt from it: a few pages should be compared with the live site.
