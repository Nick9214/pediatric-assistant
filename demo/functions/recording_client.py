"""An OpenAI client that records the calls of one request, for the demo trace.

The demo must show what happens inside the service without changing it. The
service code receives this client instead of the real one: it forwards every call
to the real client, and keeps a copy of what went in and came out, with timings.
The same place injects the failures the demo can simulate, so the service code
runs unchanged in every scenario.
"""

from dataclasses import dataclass, field
from operator import attrgetter
from time import perf_counter
from types import SimpleNamespace
from typing import Any

import numpy as np
from openai import OpenAI, OpenAIError

from app.models import GroundedAnswer
from demo.models.demo_models import Simulation

# An id that is in no corpus: citing it is what a model inventing a source would do.
INVENTED_DOCUMENT_ID = "SIP-999"


@dataclass
class RecordedEmbeddingCall:
    """One embeddings call: the text embedded, its vector and the time taken.

    The text is the question, or the classifier's rewrite of a follow-up (D-047).
    """

    model: str
    text: str
    duration_ms: float
    vector: np.ndarray


@dataclass
class RecordedAnswerCall:
    """One structured-output call (classifier or answer model), as sent and as returned.

    `output_format` is the name of the Pydantic model asked for, which tells the
    classifier call from the answer call. `model_output` is what the model
    returned; `output_seen_by_code` is what the service received, different only
    when a failure was injected.
    """

    model: str
    output_format: str
    messages: list[dict[str, str]]
    duration_ms: float | None = None
    model_output: Any = None
    output_seen_by_code: Any = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    error: str | None = None


@dataclass
class CallRecord:
    """The calls of one request, in the order they were made."""

    embedding_calls: list[RecordedEmbeddingCall] = field(default_factory=list)
    answer_calls: list[RecordedAnswerCall] = field(default_factory=list)


class RecordingOpenAIClient:
    """Stands in for `openai.OpenAI` in one request: forwards, records, injects failures.

    It exposes only the two methods the service uses, `embeddings.create` and
    `responses.parse`, with the same signature. A class is needed because the
    service code calls the client through these attributes.
    """

    def __init__(self, client: OpenAI, simulate: Simulation | None) -> None:
        """Wrap the real client for one request.

        Args:
            client: The real client, shared by the service.
            simulate: The failure to inject into this request, if any.
        """
        self.client = client
        self.simulate = simulate
        self.record = CallRecord()
        self.embeddings = SimpleNamespace(create=self.create_embeddings)
        self.responses = SimpleNamespace(parse=self.parse_response)

    def create_embeddings(self, model: str, input: list[str]) -> Any:
        """Forward an embeddings call and keep the first vector (the question)."""
        start = perf_counter()
        response = self.client.embeddings.create(model=model, input=input)
        duration_ms = (perf_counter() - start) * 1000
        first = min(response.data, key=attrgetter("index"))
        self.record.embedding_calls.append(
            RecordedEmbeddingCall(
                model=model,
                text=input[first.index],
                duration_ms=duration_ms,
                vector=np.array(first.embedding, dtype=np.float32),
            )
        )
        return response

    def parse_response(
        self, model: str, input: list[dict[str, str]], text_format: type, **options: Any
    ) -> Any:
        """Forward a structured-output call, or fail it, and record what happened.

        Raises:
            openai.OpenAIError: When an outage is simulated, or the real call fails.
        """
        call = RecordedAnswerCall(model=model, output_format=text_format.__name__, messages=input)
        self.record.answer_calls.append(call)
        if self.simulate == Simulation.OUTAGE:
            call.error = "Simulated outage"
            # The service catches OpenAIError and returns the UNAVAILABLE answer.
            raise OpenAIError("Simulated outage")

        start = perf_counter()
        try:
            # `options` carries the other request settings, e.g. the reasoning effort.
            response = self.client.responses.parse(
                model=model, input=input, text_format=text_format, **options
            )
        except (OpenAIError, ValueError) as error:
            # ValueError: the SDK could not parse the output into the model.
            call.error = type(error).__name__
            raise
        call.duration_ms = (perf_counter() - start) * 1000
        usage = getattr(response, "usage", None)
        call.input_tokens = getattr(usage, "input_tokens", None)
        call.output_tokens = getattr(usage, "output_tokens", None)
        call.model_output = response.output_parsed
        call.output_seen_by_code = response.output_parsed

        if response.output_parsed is None:
            # A refusal: the service will return the UNAVAILABLE answer.
            call.error = "No structured output (refusal)"
        elif self.simulate == Simulation.INVALID_CITATION and isinstance(
            response.output_parsed, GroundedAnswer
        ):
            # Add a citation to a document that was not retrieved; the service reads
            # only `output_parsed`, so a minimal response object is enough.
            altered = response.output_parsed.model_copy(
                update={
                    "used_document_ids": [
                        *response.output_parsed.used_document_ids,
                        INVENTED_DOCUMENT_ID,
                    ]
                }
            )
            call.output_seen_by_code = altered
            return SimpleNamespace(output_parsed=altered)
        return response
