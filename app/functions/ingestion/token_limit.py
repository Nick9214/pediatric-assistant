"""Check that a document fits the embedding model's input limit (D-027).

Each document is embedded whole, so it must not exceed the model's maximum input.
We check before calling OpenAI, to fail with the document's name instead of a
generic API error, and never truncate silently.

Values from the OpenAI embeddings documentation (checked 2026-12-17): the
third-generation embedding models use the `cl100k_base` encoding and accept at
most 8192 tokens per input.
"""

import tiktoken

EMBEDDING_ENCODING = "cl100k_base"
EMBEDDING_MAX_INPUT_TOKENS = 8192


def count_tokens(text: str) -> int:
    """Count the tokens of a text as the embedding model sees them.

    Note: the first call downloads the encoding file once and caches it locally.

    Args:
        text: The text to measure.

    Returns:
        The number of tokens.
    """
    return len(tiktoken.get_encoding(EMBEDDING_ENCODING).encode(text))


def check_document_fits_embedding_limit(document_id: str, token_count: int) -> None:
    """Fail if a document is too long to be embedded whole.

    Args:
        document_id: Id of the document, used in the error message.
        token_count: Length of the document in tokens.

    Raises:
        ValueError: If the document exceeds the limit. The fix is to remove it from
            the document list (D-027), not to truncate it.
    """
    if token_count > EMBEDDING_MAX_INPUT_TOKENS:
        raise ValueError(
            f"Document '{document_id}' has {token_count} tokens, over the limit of "
            f"{EMBEDDING_MAX_INPUT_TOKENS}. Remove it from the document list (D-027)."
        )
