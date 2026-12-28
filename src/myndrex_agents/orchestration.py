"""Compile explicitly delegated specialist plans into one restartable workflow."""

from dataclasses import dataclass

from .workflow import Agent, Approval, Policy, Step, digest


@dataclass(frozen=True)
class Specialist:
    agent: Agent
    inputs: tuple[str, ...] = ()
    exports: tuple[str, ...] = ()


def team(name: str, *members: Specialist) -> Agent:
    """Only declared exports can cross specialist boundaries. Use unique step/tool names."""
    steps: list[Step] = []
    automatic: list[str] = []
    approvals: list[Approval] = []
    owners: set[str] = set()
    exported: set[str] = set()
    outputs = {step.name for m in members for step in m.agent.steps}
    manifest = []
    for member in members:
        agent = member.agent
        if agent.name in owners:
            raise ValueError("Repeated specialist")
        owners.add(agent.name)
        local = {s.name for s in agent.steps}
        if set(member.inputs) & outputs or not set(member.exports) <= local:
            raise ValueError("Invalid team inputs or exports")
        reads = {key for s in agent.steps for key in s.reads} - local
        if not reads <= exported.union(member.inputs):
            raise ValueError("Undeclared input or unavailable handoff")
        if set(member.inputs) - reads:
            raise ValueError("Unused specialist input")
        steps.extend(agent.steps)
        automatic.extend(agent.policy.automatic)
        approvals.extend(agent.policy.approvals)
        exported.update(member.exports)
        manifest.append((agent.name, agent.fingerprint, member.inputs, member.exports))
    return Agent(
        name,
        tuple(steps),
        Policy(tuple(automatic), tuple(approvals)),
        revision=digest(manifest),
    )
