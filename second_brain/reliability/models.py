"""Transport-independent contract. No paid or remote providers are enabled here."""

from collections import deque
from typing import Protocol

from pydantic import Field

from ..db import dumps
from ..models import StrictModel
from .schema import Blocked


class Capabilities(StrictModel):
    context_window: int = Field(ge=512)
    max_output_tokens: int = Field(ge=1)
    features: frozenset[str] = frozenset()
    # Explicit model-version manifest; not an inference from a provider name.
    verified_live: bool = False


class ModelRequest(StrictModel):
    context: dict
    max_output_tokens: int = Field(ge=1)
    required_features: frozenset[str] = frozenset()
    attempt: int = Field(ge=0)
    failure_codes: list[str] = Field(default_factory=list)


class ModelResponse(StrictModel):
    text: str = Field(max_length=1_000_000)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cost: float | None = Field(default=None, ge=0, allow_inf_nan=False)


class ModelAdapter(Protocol):
    name: str
    version: str
    capabilities: Capabilities

    def generate(self, request: ModelRequest) -> ModelResponse: ...


class ProviderUnavailable(Exception):
    pass


def preflight(adapter: ModelAdapter, request: ModelRequest) -> None:
    cap = adapter.capabilities
    if request.required_features - cap.features:
        raise Blocked("unsupported_capability")
    if request.max_output_tokens > cap.max_output_tokens:
        raise Blocked("output_limit")
    # Conservative bytes rather than a provider-specific tokenizer. Reserve
    # framing overhead; a future transport must also check its encoded payload.
    if (
        len(dumps(request.model_dump(mode="json")).encode()) + request.max_output_tokens + 256
        > cap.context_window
    ):
        raise Blocked("model_context_overflow")


def invoke(adapter: ModelAdapter, request: ModelRequest) -> ModelResponse:
    preflight(adapter, request)
    return ModelResponse.model_validate(adapter.generate(request))


# Output submitted by an external client: the producing model is not known.
UNVERIFIED_CLIENT_VERSION = "unverified-client-output"


class ScriptedAdapter:
    """Offline test double. Names never establish a live provider integration."""

    capabilities = Capabilities(context_window=32000, max_output_tokens=4096)

    def __init__(self, responses, name="mock-alpha", version="script-v1"):
        self.responses = deque(responses)
        self.name, self.version = name, version
        self.requests: list[ModelRequest] = []

    def generate(self, request):
        self.requests.append(request.model_copy(deep=True))
        if not self.responses:
            raise ProviderUnavailable()
        value = self.responses.popleft()
        if isinstance(value, Exception):
            raise value
        return ModelResponse(text=value)
