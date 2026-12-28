"""Bounded, payload-free model call traces with optional caller-supplied rates."""

import math
from collections import deque
from dataclasses import asdict, dataclass
from time import perf_counter
from typing import Protocol, runtime_checkable

from .models import Completion, Model
from .workflow import encode


@runtime_checkable
class UsageModel(Protocol):
    def complete_with_usage(self, prompt: str) -> Completion: ...


@dataclass(frozen=True)
class Rates:
    """Amounts in one chosen currency per million tokens."""

    input: float
    output: float

    def __post_init__(self) -> None:
        if any(v < 0 or not math.isfinite(v) for v in (self.input, self.output)):
            raise ValueError("Invalid token price")


@dataclass(frozen=True)
class Trace:
    elapsed_ms: float
    success: bool
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost: float | None


class Meter:
    """One instance per request or worker. Never retain prompts, replies or error text."""

    def __init__(self, model: Model, *, rates: Rates | None = None, capacity: int = 100):
        if capacity < 1:
            raise ValueError("Expected a positive trace capacity")
        self._model = model
        self._rates = rates
        self._traces: deque[Trace] = deque(maxlen=capacity)

    @property
    def traces(self) -> tuple[Trace, ...]:
        return tuple(self._traces)

    def export(self) -> str:
        return encode([asdict(t) for t in self._traces])

    def complete(self, prompt: str) -> str:
        start = perf_counter()
        response = None
        try:
            response = (
                self._model.complete_with_usage(prompt)
                if isinstance(self._model, UsageModel)
                else Completion(self._model.complete(prompt))
            )
            return response.text
        finally:
            incoming = response.input_tokens if response else None
            outgoing = response.output_tokens if response else None
            cost = None
            if self._rates and incoming is not None and outgoing is not None:
                cost = (
                    incoming * self._rates.input + outgoing * self._rates.output
                ) / 1_000_000
            self._traces.append(
                Trace(
                    (perf_counter() - start) * 1000,
                    response is not None,
                    incoming,
                    outgoing,
                    cost,
                )
            )
