"""Immutable definitions and validation of the capabilities granted to an agent."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from json import dumps
from typing import Any

Data = dict[str, Any]


def encode(value: object) -> str:
    """Canonical JSON for snapshots and stored payloads."""
    return dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def digest(value: object) -> str:
    return sha256(encode(value).encode()).hexdigest()


def _name(value: str) -> None:
    if not isinstance(value, str) or not value.isidentifier() or not value.isascii():
        raise ValueError("Expected an ASCII identifier")


@dataclass(frozen=True)
class Tool:
    """A trusted host function receiving only the declared inputs for one step."""

    name: str
    call: Callable[[Data], object]
    revision: str = "1"

    def __post_init__(self) -> None:
        _name(self.name)
        if (
            not callable(self.call)
            or not isinstance(self.revision, str)
            or not self.revision.strip()
        ):
            raise ValueError("A callable and a nonempty revision are required")


@dataclass(frozen=True)
class Step:
    """Save a tool's JSON result under name. Reads are top-level input or earlier result names."""

    name: str
    tool: Tool
    reads: tuple[str, ...] = ()
    alternatives: tuple[Tool, ...] = ()
    instruction: str = ""

    def __post_init__(self) -> None:
        _name(self.name)
        object.__setattr__(self, "reads", tuple(self.reads))
        object.__setattr__(self, "alternatives", tuple(self.alternatives))
        for key in self.reads:
            _name(key)
        if len(set(self.reads)) != len(self.reads):
            raise ValueError("Duplicate input")
        if len({tool.name for tool in self.options}) != len(self.options):
            raise ValueError("Duplicate option")
        if bool(self.alternatives) != bool(self.instruction.strip()):
            raise ValueError("Supply routing instructions exactly when choices are present")

    @property
    def options(self) -> tuple[Tool, ...]:
        return (self.tool, *self.alternatives)


@dataclass(frozen=True)
class Approval:
    """One tool requiring one specific authenticated host principal."""

    tool: str
    person: str

    def __post_init__(self) -> None:
        _name(self.tool)
        if (
            not isinstance(self.person, str)
            or not self.person.strip()
            or self.person.strip() != self.person
            or self.person == "*"
        ):
            raise ValueError("A named approver is required")


@dataclass(frozen=True)
class Policy:
    """An explicit partition of automatic and approval-only tools."""

    automatic: tuple[str, ...] = ()
    approvals: tuple[Approval, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "automatic", tuple(self.automatic))
        object.__setattr__(self, "approvals", tuple(self.approvals))
        names = [*self.automatic, *(gate.tool for gate in self.approvals)]
        for name in names:
            _name(name)
        if len(set(names)) != len(names):
            raise ValueError("Duplicate or conflicting permissions")

    def approver(self, tool: str) -> str | None:
        if tool in self.automatic:
            return None
        for gate in self.approvals:
            if gate.tool == tool:
                return gate.person
        raise PermissionError("Undeclared tool")


@dataclass(frozen=True)
class Agent:
    """A fixed sequence of steps with an explicit autonomy policy."""

    name: str
    steps: tuple[Step, ...]
    policy: Policy
    revision: str = ""

    def __post_init__(self) -> None:
        _name(self.name)
        object.__setattr__(self, "steps", tuple(self.steps))
        outputs = {s.name for s in self.steps}
        if not outputs or len(outputs) != len(self.steps):
            raise ValueError("Steps must be nonempty and uniquely named")
        tools: dict[str, Tool] = {}
        for step in self.steps:
            if outputs.intersection(step.reads):
                raise ValueError("A step cannot read a future result")
            outputs.remove(step.name)
            for tool in step.options:
                self.policy.approver(tool.name)
                if tools.setdefault(tool.name, tool) is not tool:
                    raise ValueError("Tool name reused by a different handler")
        if len(tools) != len(self.policy.automatic) + len(self.policy.approvals):
            raise ValueError("Unused permissions")

    @property
    def fingerprint(self) -> str:
        """Bind approvals to the declared plan including handler revisions."""
        plan = digest(
            [
                self.name,
                [
                    [
                        s.name,
                        s.reads,
                        s.instruction,
                        [(t.name, t.revision, self.policy.approver(t.name)) for t in s.options],
                    ]
                    for s in self.steps
                ],
            ]
        )
        return digest([plan, self.revision]) if self.revision else plan
