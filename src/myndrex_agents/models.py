"""Synchronous text generation with no provider dependencies at import time."""

from collections.abc import Iterator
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

    def stream(self, prompt: str) -> Iterator[str]:
        yield self.reply


class ModelError(RuntimeError):
    """Provider did not return usable text."""


@dataclass(frozen=True)
class Completion:
    text: str = field(repr=False)
    input_tokens: int | None = None
    output_tokens: int | None = None


def _completion(text: object, response: Any) -> Completion:
    usage = getattr(response, "usage", None)
    return Completion(
        _text(text), getattr(usage, "input_tokens", None), getattr(usage, "output_tokens", None)
    )


@dataclass(frozen=True)
class OpenAI:
    """Adapter for an already configured synchronous OpenAI Responses client."""

    client: Any = field(repr=False)
    model: str

    def complete(self, prompt: str) -> str:
        return self.complete_with_usage(prompt).text

    def complete_with_usage(self, prompt: str) -> Completion:
        response = self.client.responses.create(model=self.model, input=prompt, store=False)
        if response.status != "completed":
            raise ModelError("Incomplete response")
        return _completion(response.output_text, response)

    def stream(self, prompt: str) -> Iterator[str]:
        """Yield display text only. Require a successful terminal event."""
        received = False
        with self.client.responses.create(
            model=self.model, input=prompt, store=False, stream=True
        ) as events:
            for event in events:
                if event.type == "response.output_text.delta":
                    received |= bool(event.delta.strip())
                    yield event.delta
                elif event.type == "response.completed" and received:
                    return
                elif event.type in {"response.failed", "response.incomplete", "error"}:
                    break
        raise ModelError("Missing text or incomplete response stream")


@dataclass(frozen=True)
class Anthropic:
    """Adapter for an already configured synchronous Anthropic Messages client."""

    client: Any = field(repr=False)
    model: str

    def complete(self, prompt: str) -> str:
        return self.complete_with_usage(prompt).text

    def complete_with_usage(self, prompt: str) -> Completion:
        message = self.client.messages.create(
            model=self.model, max_tokens=1024, messages=[{"role": "user", "content": prompt}]
        )
        if message.stop_reason != "end_turn":
            raise ModelError("Incomplete message")
        return _completion(
            "".join(b.text for b in message.content if b.type == "text"), message
        )

    def stream(self, prompt: str) -> Iterator[str]:
        """Yield display text only. Reject truncated or empty messages."""
        received = False
        with self.client.messages.stream(
            model=self.model, max_tokens=1024, messages=[{"role": "user", "content": prompt}]
        ) as stream:
            for chunk in stream.text_stream:
                received |= bool(chunk.strip())
                yield chunk
            if not received or stream.get_final_message().stop_reason != "end_turn":
                raise ModelError("Missing text or incomplete message stream")


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ModelError("Missing text")
    return value.strip()
