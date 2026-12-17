# MYNDREX Agents

Build a Python agent whose tools have explicit limits. Let it calculate, route a
document or draft a result, then pause before a named reviewer authorises a
specific action. A SQLite file can keep the request alive across restarts.

For Python developers embedding workflows in an existing service, script or job.
Version 0.1.0 requires Python 3.11+ and has no third-party runtime dependencies.
This is a private evaluation release. Only authorised recipients may use it.

## Install

From the project root with the supplied wheel in `dist/`, run one offline command.

```shell
python -m pip install --no-index ./dist/myndrex_agents-0.1.0-py3-none-any.whl
```

From a source-only checkout, use `python -m pip install .` instead. A source
build needs setuptools 77 or later. The wheel needs no build tools.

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

Run these commands from the project root after installation. All data and
decisions are fictional. The examples need no accounts or network connection.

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
- [Change log](CHANGELOG.md) and [licence](LICENSE)
