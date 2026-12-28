# MYNDREX Agents

Build Python agents that classify documents, retrieve cited answers in Arabic
and English, and pass work between specialists. Define which tools can run
automatically and which must wait for a named reviewer. A SQLite record keeps
the decision and its exact arguments available across restarts.

The core runs on Python 3.11+ with no third-party dependencies. Train a small
text classifier locally or connect a synchronous OpenAI or Anthropic client
for routing, answer generation and document checks.

## Install

Install the wheel from the [v0.2.0 release](https://github.com/Myndrex/myndrex-agents/releases/tag/v0.2.0).

```shell
python -m pip install https://github.com/Myndrex/myndrex-agents/releases/download/v0.2.0/myndrex_agents-0.2.0-py3-none-any.whl
```

For offline installation, download the wheel and run
`python -m pip install --no-index ./myndrex_agents-0.2.0-py3-none-any.whl`
in the download directory. To build from a source checkout, run
`python -m pip install .` from the repository root. This requires setuptools 77 or later.

## First workflow

```python
from myndrex_agents import Agent, Policy, Runner, Step
from myndrex_agents.classification import Classifier

router = Classifier([
    ("payment invoice", "finance"), ("فاتورة دفع", "finance"),
    ("annual leave", "people"), ("إجازة سنوية", "people"),
])
classify = router.tool("classify", "text", revision="1")
step = Step("category", classify, reads=("text",))
agent = Agent("intake", (step,), Policy(automatic=("classify",)))
with Runner(agent) as runner:
    run = runner.start({"text": "invoice payment due"})
    print(run.status, run.data["category"])
```

Expected output is `completed finance`. Try `"parking permit"` instead. The
classifier returns `None` when it recognises no terms. The host can send that
case for manual review. The four training examples illustrate the API.

## Try six offline examples

Extract the [source archive](https://github.com/Myndrex/myndrex-agents/releases/download/v0.2.0/myndrex_agents-0.2.0.tar.gz)
and run any command below from its root after installing the wheel. Each
example uses fictional inputs and runs without a provider account.

| Command | What to check |
|---|---|
| [`python examples/policy_search.py`](examples/policy_search.py) | Find Arabic and English passages, match an Arabic query to an English travel policy using aliases, and abstain on parking. |
| [`python examples/procurement.py`](examples/procurement.py) | Exclude an ineligible bid and require approval before a simulated order. |
| [`python examples/document_review.py`](examples/document_review.py) | Classify an invoice, mask a contact, check the arithmetic and locate the total on line 5. |
| [`python examples/invoice_approval.py`](examples/invoice_approval.py) | Reopen a pending decision after a restart and read the event sequence. |
| [`python examples/leave_request.py`](examples/leave_request.py) | Reject a five-day request without changing the three-day balance. |
| [`python examples/document_intake.py`](examples/document_intake.py) | Test tool routing with a fixed model reply. |

Run `python examples/benchmark.py` for eight routing cases and six source
selection cases. Five expect abstention. These small regression checks use
fictional data. Measure accuracy separately on representative inputs.

## Generate a cited answer

```python
from myndrex_agents.retrieval import Index, Passage

policies = Index([Passage("TR-4", "Submit travel receipts within 14 days.")])
print(policies.answer("travel receipts"))  # Offline passage lookup
```

For retrieval-augmented generation, call
`policies.generate("When are travel receipts due?", model)` with a configured
adapter. A successful result contains the answer, source ID and a verbatim
quote. The library rejects a quote absent from the selected passage.
A reviewer still needs to check whether that quote supports the answer.
See the [developer guide](docs/capabilities.md) for model controls and evaluation.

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
