# Design principles

The principles behind the choices in `DECISIONS.md`. Each one links to the decisions where it was applied.

1. **Don't complicate a stage until we know it is needed and feasible.** Build the simple version, measure it, and add complexity only where the numbers show a need and we know how to do it well. *Applied in:* D-007 (score threshold), D-019 (regeneration), D-023 (hybrid retrieval), D-025 (large embedding model), D-027 (splitting documents), D-033 (retrieval refinements).
2. **Spend time where the challenge looks (80/20).** Grounding, refusals, testing and clarity come first; infrastructure and polish come after. *Applied in:* D-003 (hybrid excluded), D-008, D-009, D-010, D-013.
3. **Measure, don't guess.** Every accepted cost has a test category that measures it, and a naive baseline makes each improvement visible. *Applied in:* D-002, D-016 (over-triage), D-019 (false positives).
4. **Safety is guaranteed by code, not by prompts.** The model understands language; deterministic code enforces the rules whose violation is dangerous. *Applied in:* D-005, D-006, D-016, D-019, D-020.
5. **When errors are not symmetric, err on the safe side.** Sending a parent to the doctor without need is far less serious than reassuring them wrongly; an unhelpful answer is better than an unsafe one. *Applied in:* D-016, D-017, D-018.
6. **Predictable over flexible.** A fixed workflow whose steps are known in advance, rather than an agent that rediscovers them. *Applied in:* D-002, D-022.
7. **Don't build for a future we haven't decided on.** No "ready for" interfaces or extension points without a concrete need. *Applied in:* D-008, D-024.
8. **Make problems show up where we can see them.** Prefer failing loudly at ingestion or at startup to failing silently in front of a parent. *Applied in:* D-003, D-027 (error on documents over the limit), step 2 (the service refuses to start if the index is missing or was built with another embedding model).
9. **Respect the sources' rules.** No disguised automated clients, and robots.txt is honoured. *Applied in:* `docs/SOURCES.md`, D-011.
10. **Be explicit about limits.** Conscious deviations from the requirements are stated, not hidden. *Applied in:* D-008, D-012.
