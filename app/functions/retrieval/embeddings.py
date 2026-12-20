"""Turn texts into vectors with the OpenAI embeddings API.

Used at ingestion for the documents and, at answer time, for each question.
"""

from operator import attrgetter

import numpy as np
from openai import OpenAI


def embed_texts(client: OpenAI, texts: list[str], model: str) -> np.ndarray:
    """Embed several texts in one API call.

    One call is enough for our corpus: the API accepts up to 2048 inputs and
    300,000 tokens per request, and a dozen documents of at most 8192 tokens stay
    well below both.

    Args:
        client: The OpenAI client.
        texts: The texts to embed; none may be empty.
        model: The embedding model name.

    Returns:
        A float32 matrix with one row per text, in the same order as `texts`.
        OpenAI embeddings have unit length, so a dot product between two rows is
        their cosine similarity (D-024).

    Raises:
        openai.OpenAIError: If the API call fails.
    """
    response = client.embeddings.create(model=model, input=texts)
    # Each item carries the position of its input: sort by it rather than relying
    # on the order of the response.
    ordered = sorted(response.data, key=attrgetter("index"))
    return np.array([item.embedding for item in ordered], dtype=np.float32)
