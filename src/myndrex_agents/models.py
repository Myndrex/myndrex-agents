"""Synchronous text generation with no provider dependencies at import time."""

from dataclasses import dataclass, field
from typing import Any, Protocol


class Model(Protocol):
    def complete(self, prompt: str) -> str:
        """Return text or raise an error. Never invoke tools from a connector."""
        ...


@dataclass(frozen=True)
class Offline:
    """Deterministic test double. No network or inference."""

    reply: str

    def complete(self, prompt: str) -> str:
        return self.reply


class ModelError(RuntimeError):
    """Provider did not return usable text."""


@dataclass(frozen=True)
class OpenAI:
    """Adapter for an already configured synchronous OpenAI Responses client."""

    client: Any = field(repr=False)
    model: str

    def complete(self, prompt: str) -> str:
        response = self.client.responses.create(model=self.model, input=prompt, store=False)
        if response.status != "completed":
            raise ModelError("Incomplete response")
        return _text(response.output_text)


@dataclass(frozen=True)
class Anthropic:
    """Adapter for an already configured synchronous Anthropic Messages client."""

    client: Any = field(repr=False)
    model: str

    def complete(self, prompt: str) -> str:
        message = self.client.messages.create(
            model=self.model, max_tokens=1024, messages=[{"role": "user", "content": prompt}]
        )
        if message.stop_reason != "end_turn":
            raise ModelError("Incomplete message")
        return _text("".join(b.text for b in message.content if b.type == "text"))


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ModelError("Missing text")
    return value.strip()
