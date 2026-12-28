"""Train a small multinomial Naive Bayes router locally."""

import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from .guardrails import check_text
from .retrieval import tokens
from .workflow import Data, Tool


@dataclass(frozen=True)
class Prediction:
    label: str | None
    probability: float
    matched_terms: int


class Classifier:
    """Laplace smoothing and an explicit abstention threshold. Scores are uncalibrated."""

    def __init__(self, samples: Iterable[tuple[str, str]]):
        counts: dict[str, Counter[str]] = defaultdict(Counter)
        docs: Counter[str] = Counter()
        vocab: set[str] = set()
        for text, label in samples:
            check_text(label, limit=100)
            words = tokens(check_text(text))
            if not words:
                raise ValueError("Training sample has no terms")
            counts[label].update(words)
            docs[label] += 1
            vocab.update(words)
        if len(docs) < 2:
            raise ValueError("Provide at least two classes")
        self._vocab = vocab
        self._counts = dict(counts)
        self._prior = {label: math.log(count / docs.total()) for label, count in docs.items()}
        self._denom = {k: v.total() + len(vocab) for k, v in counts.items()}

    def predict(self, text: str, *, threshold: float = 0.65) -> Prediction:
        if not 0 <= threshold <= 1:
            raise ValueError("Threshold outside [0,1]")
        words = [t for t in tokens(check_text(text)) if t in self._vocab]
        if not words:
            return Prediction(None, 0.0, 0)
        scores = {
            label: self._prior[label]
            + sum(math.log((counts[t] + 1) / self._denom[label]) for t in words)
            for label, counts in self._counts.items()
        }
        best = max(scores, key=lambda k: scores[k])
        peak = scores[best]
        probability = 1 / sum(math.exp(s - peak) for s in scores.values())
        tie = sum(math.isclose(s, peak, abs_tol=1e-12) for s in scores.values()) > 1
        return Prediction(
            None if tie or probability < threshold else best, probability, len(words)
        )

    def tool(self, name: str, field: str, *, revision: str, threshold: float = 0.65) -> Tool:
        """Register a classifier as a workflow step. Bump revision on retraining."""

        def classify(data: Data) -> str | None:
            return self.predict(data[field], threshold=threshold).label

        return Tool(name, classify, revision)
