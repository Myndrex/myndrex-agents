"""Bound text, mask selected identifiers and reject ambiguous model responses."""

import json
import math
import re
from dataclasses import dataclass
from typing import Any

from .models import Model


class ValidationError(ValueError):
    """A boundary check failed. Messages omit the supplied text."""


def check_text(text: str, *, limit: int = 32_000) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > limit:
        raise ValidationError("Invalid text length")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", text):
        raise ValidationError("Unsupported character")
    return text


_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.\w+")
_PHONE = re.compile(r"(?<!\w)\+?\d(?:[ ()-]?\d){8,14}(?!\w)")


def redact(text: str) -> str:
    """Best effort for common email addresses and phone-like digit strings."""
    return _PHONE.sub("[number]", _EMAIL.sub("[email]", text))


def _pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(items)
    if len(obj) != len(items):
        raise ValidationError("Repeated JSON field")
    return obj


def parse_object(text: str, schema: dict[str, type]) -> dict[str, Any]:
    """Require exactly the declared scalar fields, with no implicit coercion."""
    check_text(text)
    try:
        obj = json.loads(text, object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        raise ValidationError("Invalid JSON") from None
    if not isinstance(obj, dict) or obj.keys() != schema.keys():
        raise ValidationError("Unexpected fields")
    for key, kind in schema.items():
        value = obj[key]
        if kind not in (str, int, float, bool) or type(value) is not kind:
            raise ValidationError("Unexpected type")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValidationError("Non-finite number")
        if isinstance(value, str):
            check_text(value)
    return obj


@dataclass(frozen=True)
class Guarded:
    """Apply limits and optional masking to both sides of a text model call."""

    model: Model
    max_input: int = 32_000
    max_output: int = 4_000
    mask: bool = True

    def complete(self, prompt: str) -> str:
        request = check_text(prompt, limit=self.max_input)
        reply = self.model.complete(redact(request) if self.mask else request)
        check_text(reply, limit=self.max_output)
        return redact(reply) if self.mask else reply
