"""Evaluate exact route labels and cited responses on caller-supplied cases."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from .retrieval import Answer, Passage


@dataclass(frozen=True)
class Case:
    name: str
    query: str
    expected: str | None


@dataclass(frozen=True)
class Report:
    total: int
    correct: int
    abstained: int
    failures: tuple[str, ...]
    unsupported: tuple[str, ...]

    @property
    def accuracy(self) -> float:
        return self.correct / self.total


def evaluate(
    cases: Iterable[Case],
    predict: Callable[[str], str | None | Passage | Answer],
    *,
    sources: Mapping[str, str] | None = None,
) -> Report:
    """Expect a route label, a source identifier or None. Check returned quotes against source text."""
    seen: set[str] = set()
    failures = []
    unsupported = []
    abstained = 0
    for case in cases:
        if not case.name.strip() or case.name in seen:
            raise ValueError("Expected unique case names")
        seen.add(case.name)
        result = predict(case.query)
        if isinstance(result, Answer):
            result = result.citation
        actual: str | None
        if isinstance(result, Passage):
            if sources is None:
                raise ValueError("Supply source texts to evaluate citations")
            if not result.text.strip() or result.text not in sources.get(result.source, ""):
                unsupported.append(case.name)
                failures.append(case.name)
                continue
            actual = result.source
        else:
            if sources is not None and result is not None:
                raise ValueError("Expected a cited passage or abstention")
            actual = result
        if actual is None:
            abstained += 1
        if actual != case.expected:
            failures.append(case.name)
    if not seen:
        raise ValueError("Empty evaluation")
    return Report(
        len(seen), len(seen) - len(failures), abstained, tuple(failures), tuple(unsupported)
    )
