"""Approve a simulated invoice after closing and reopening the local database."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from myndrex_agents import Agent, Approval, Policy, Runner, Step, Tool


def main() -> None:
    total = Tool("sum_lines", lambda data: sum(data["lines"]))
    record = Tool(
        "record_invoice", lambda data: f"Recorded {data['invoice']} for AED {data['total']}"
    )
    agent = Agent(
        "invoices",
        (Step("total", total, ("lines",)), Step("receipt", record, ("invoice", "total"))),
        Policy(automatic=("sum_lines",), approvals=(Approval("record_invoice", "Nora"),)),
    )
    with TemporaryDirectory() as folder:
        db = Path(folder) / "invoices.sqlite"
        with Runner(agent, database=db) as runner:
            run = runner.start({"invoice": "INV-017", "lines": [400, 850]})
            print(f"{run.status} | {run.data['invoice']} | AED {run.data['total']}")

        with Runner(agent, database=db) as runner:
            review = runner.get(run.id).pending
            if review is None:
                raise RuntimeError("Expected an invoice awaiting approval")
            # Simulate Nora's decision. A real host supplies the authenticated identity.
            done = runner.decide(run.id, actor="Nora", reference=review.reference, approve=True)
            print(f"{done.status} | {done.data['receipt']}")
            events = json.loads(runner.export(run.id))
            print("Audit | " + " > ".join(event["kind"] for event in events))


if __name__ == "__main__":
    main()
