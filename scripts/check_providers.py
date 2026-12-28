"""Opt-in provider checks. Never print generated text, credentials or exception messages."""

import argparse
import os
from importlib import import_module

from myndrex_agents import Agent, Anthropic, Approval, Model, OpenAI, Policy, Runner, Step, Tool
from myndrex_agents.guardrails import Guarded
from myndrex_agents.intelligence import Field, extract
from myndrex_agents.observability import Meter
from myndrex_agents.retrieval import Index, Passage


def exercise(model: Model) -> None:
    calls: list[str] = []

    def record(data: dict[str, str]) -> str:
        calls.append(data["document"])
        return "recorded"

    step = Step(
        "decision",
        Tool("invoice", record),
        reads=("document",),
        alternatives=(Tool("other", lambda _: "other"),),
        instruction="Select invoice for an invoice, otherwise select other.",
    )
    policy = Policy(automatic=("other",), approvals=(Approval("invoice", "Reviewer"),))
    with Runner(Agent("intake", (step,), policy), model=model) as runner:
        run = runner.start({"document": "Fictional invoice INV-017"})
        if run.status != "waiting" or not run.pending or calls:
            raise RuntimeError("Expected gated invoice")
        done = runner.decide(
            run.id, actor="Reviewer", reference=run.pending.reference, approve=True
        )
        if done.status != "completed" or calls != ["Fictional invoice INV-017"]:
            raise RuntimeError("Expected exactly one simulated action")


def exercise_documents(model: Model) -> None:
    index = Index(
        [
            Passage("TR-04", "Submit travel receipts within 14 days."),
            Passage("TR-07", "Keep meal receipts for 90 days."),
        ]
    )
    answer = index.generate("When must I submit travel receipts?", model, min_overlap=0.25)
    if (
        answer is None
        or answer.citation.source != "TR-04"
        or "14" not in answer.text
        or "14" not in answer.citation.text
    ):
        raise RuntimeError("Unexpected policy answer")
    result = extract(
        "Invoice: INV-017\nTotal: 430",
        {"amount": Field(("Total",), r"\d+", minimum=1)},
        model=model,
    )
    if result.values != {"amount": 430}:
        raise RuntimeError("Unexpected extraction")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--provider", choices=("anthropic", "openai"))
    parser.add_argument(
        "--documents",
        action="store_true",
        help="Also request a cited answer and an invoice extraction",
    )
    options = parser.parse_args()
    failed = False
    for name, cls, endpoint, default in (
        ("openai", OpenAI, "https://api.openai.com/v1", "gpt-4.1-mini"),
        ("anthropic", Anthropic, "https://api.anthropic.com", "claude-haiku-4-5"),
    ):
        if options.provider and name != options.provider:
            continue
        prefix = name.upper()
        key = os.getenv(prefix + "_API_KEY")
        if not key:
            print(name, "BLOCKED: missing provider credential")
            failed = True
            continue
        try:
            sdk = import_module(name)
            model_id = os.getenv(prefix + "_MODEL") or default
            factory = getattr(sdk, cls.__name__)
            with factory(api_key=key, base_url=endpoint, timeout=30, max_retries=0) as client:
                meter = Meter(cls(client, model_id))
                guarded = Guarded(meter)
                exercise(guarded)
                if options.documents:
                    exercise_documents(guarded)
            print(name, "PASS", meter.export())
        except Exception as exc:
            print(name, "FAIL:", type(exc).__name__)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
