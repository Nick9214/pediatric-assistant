# Demo simplifications

Choices made for practicality: they keep the prototype small and easy to run, and a production system would make them differently. Each row says what we did, why, and what production would use instead. These are not planned work (see `docs/FUTURE_WORK.md`): they describe the distance between this demo and a product.

| Area | In the demo | Why (practicality) | In production | Ref. |
|---|---|---|---|---|
| Vector index | In memory with numpy, loaded at startup | A dot product on a dozen vectors needs no infrastructure, and reviewers start the demo without Docker or a database | A vector database (e.g. pgvector, Qdrant) with metadata filters and incremental updates | D-024 |
| Prompts | Written in the code, versioned with it; the prompt version is saved with every evaluation run | No extra tool to install or run | A prompt registry (e.g. MLflow Prompt Registry), with each prompt version linked to its evaluation results | §3 of `CLAUDE.md` |
| Embeddings | OpenAI `text-embedding-3-large` through the API | Same provider as the rest of the stack: no model to host | An open embedding model such as EmbeddingGemma 2 (Google, Apache 2.0): a better trade-off between quality and cost, no cost per call, it can run in-house so health data stays inside, and it is multimodal (text, images, audio, video), so images in posters and leaflets could be indexed too | D-031 |
| Knowledge base | 26 short, single-topic SIP pages, selected and cleaned outside the repository into one JSON file | A working use case on real data without domain experts | Content curated and reviewed by pediatricians, with long documents split by them | D-027, D-035 |
| Ingestion | A command launched by hand | The corpus changes rarely and is small | A scheduled job that detects changed sources and sends new content to editorial review | D-003 |
| Run and deploy | `uv` commands, one terminal per service | Fewest tools for reviewers | Containers and an orchestrated deployment | D-010 |
| Configuration and secrets | TOML file and a git-ignored `.env` | Zero setup | A secret manager and per-environment configuration | `CLAUDE.md` §5 |
| Observability and resilience | Local technical logs; a safe message if OpenAI fails | Not storing anything is the simplest and most private choice | Tracing of every step, metrics and alerts, retries, a fallback provider, and storage that complies with health-data regulations | D-013 |
| Evaluation | A command run by hand | Runs are few and launched after each step | Run automatically on every change to prompts, retrieval or models, blocking regressions | §3 of `CLAUDE.md` |
| Judge validation | A sample of 11 verdicts, reviewed once by a second AI model | Enough to catch a badly written criterion at demo scale | A larger human-labelled set, weighted towards safety cases, with human–judge agreement tracked for every judge or criterion change | D-037 |
