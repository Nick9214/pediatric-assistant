"""Offline jobs: build the knowledge base the assistant service reads.

Run from the repository root as `python -m offline.<command>`. This package imports
the index format from `app/` (models, embeddings, index files); `app/` never
imports from here, so the service carries no ingestion code.
"""
