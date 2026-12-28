# MYNDREX Agents

Build a Python agent whose tools have explicit limits. Let it calculate, route a
document or draft a result, then pause before a named reviewer authorises a
specific action. A SQLite file can keep the request alive across restarts.

You can embed these workflows in a Python service, script or scheduled job.
Version 0.1.1 requires Python 3.11+ and has no third-party runtime dependencies.

## Install

Install the wheel from the [v0.1.1 release](https://github.com/Myndrex/myndrex-agents/releases/tag/v0.1.1).

```shell
python -m pip install https://github.com/Myndrex/myndrex-agents/releases/download/v0.1.1/myndrex_agents-0.1.1-py3-none-any.whl
```

For offline installation, download the wheel and run
`python -m pip install --no-index ./myndrex_agents-0.1.1-py3-none-any.whl`
in the download directory. To build from a source checkout, run
`python -m pip install .` from the repository root. This requires setuptools 77 or later.

## First workflow

```python
from myndrex_agents import Agent, Policy, Runner, Step, Tool

add = Tool("sum_lines", lambda d: sum(d["lines"]))
agent = Agent(
    "invoice",
    (Step("total", add, reads=("lines",)),),
    Policy(automatic=("sum_lines",)),
)
with Runner(agent) as runner:
    run = runner.start({"lines": [400, 850]})
    print(run.status, run.data["total"])
```

Expected output is `completed 1250`. The runner passes only the named inputs
to the tool and saves its return value under the step name.

## Try three offline examples

Download and extract the [source archive](https://github.com/Myndrex/myndrex-agents/releases/download/v0.1.1/myndrex_agents-0.1.1.tar.gz)
or clone the repository to get the examples. Run these commands from the
project root after installation. All data and decisions are fictional.
The examples need no accounts or network connection.

```shell
python examples/invoice_approval.py
python examples/leave_request.py
python examples/document_intake.py
```

- **Invoice.** Reopen an approval after a restart, record AED 1,250 and read the event sequence.
- **Leave.** Reject a five-day request and verify that the three-day balance is untouched.
- **Intake.** Use a fixed offline model response to route a packing slip to dispatch.

## Add a review

```python
from myndrex_agents import Agent, Approval, Policy, Runner, Step, Tool

record = Tool("record", lambda d: f"Recorded {d['ref']}")
policy = Policy(approvals=(Approval("record", "Nora"),))
agent = Agent("review", (Step("receipt", record, ("ref",)),), policy)
with Runner(agent) as runner:
    run = runner.start({"ref": "INV-017"})
    if run.pending:
        print(run.pending.person, run.pending.arguments)
        # Simulated decision. A real host authenticates the reviewer first.
        done = runner.decide(run.id, actor="Nora", reference=run.pending.reference, approve=True)
        print(done.data["receipt"])
        print(runner.export(done.id))
```

The host authenticates the person, checks access and presents the exact pending
arguments before requesting a decision. Never accept an actor name from a model.
Use a dedicated database per trust boundary. Read the [security notes](SECURITY.md)
before wiring a tool to an external system.

## Work on the package

Run `python -m unittest discover -s tests -v` after installation. The tests
exercise both the public API and the examples. See [development and verification](CONTRIBUTING.md)
for the local commit hook and clean install check.

- [Function reference and provider integration](docs/api.md)
- [Execution model and failure handling](docs/architecture.md)
- [Change log](CHANGELOG.md)

## Licence

Copyright 2026 Myndrex Artificial Intelligence Developing Services

Licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE).
