"""An OpenAI client that records the texts the assistant embeds (D-047).

With a follow-up question, the assistant searches with the classifier's rewrite,
not with the parent's words. The evaluation must score retrieval, and show the
judge the documents, for the query the assistant actually used. The task does not
return it, so this wrapper reads it from the embeddings call, without changing the
service code. (The demo has its own recorder; offline code cannot import the demo.)
"""

from types import SimpleNamespace

from openai import OpenAI


class QueryRecordingClient:
    """Stands in for `openai.OpenAI` in one evaluated question.

    It forwards both methods the service uses to the real client and keeps the
    texts sent to `embeddings.create`.
    """

    def __init__(self, client: OpenAI) -> None:
        """Wrap the real client.

        Args:
            client: The real (or fake) client the calls go to.
        """
        self.client = client
        self.embedded_texts: list[str] = []
        self.embeddings = SimpleNamespace(create=self.create_embeddings)
        self.responses = client.responses

    def create_embeddings(self, model: str, input: list[str]) -> object:
        """Record the texts, then embed them with the real client."""
        self.embedded_texts.extend(input)
        return self.client.embeddings.create(model=model, input=input)
