# Future work

Improvements we considered and deliberately postponed. These are not decisions: when one is taken up, it becomes an entry in `DECISIONS.md`.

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
- **Why postponed:** with about twelve single-topic documents, embedding similarity already tells the topics apart, so the gain is close to zero. A filter adds a specific risk: if the question's topic is misclassified, the right document is excluded and the assistant wrongly abstains.
- **When to revisit:** when the corpus holds several documents on the same topic that differ by age group, audience or date.
