# Change log

## 0.2.0 — 28 December 2026

- Train a local text router with abstention and evaluate labelled cases.
- Search Arabic and English passages and validate generated citations.
- Verify structured fields against document lines and check model proposals.
- Compose specialist workflows with explicit handoffs and persistent approvals.
- Mask common contact details, validate JSON and record model latency, usage
  and estimated cost when prices are supplied.
- Stream provisional text from OpenAI and Anthropic adapters.
- Add three offline examples, a regression benchmark and optional live checks
  for cited answers and document extraction.

## 0.1.1 — 28 December 2026

- Release the Python library under Apache 2.0 with the licence and copyright
  notice included in the wheel and source archive.
- Document installation from GitHub Releases and offline installation.
- Add an optional live provider check for routing and approval behaviour.

## 0.1.0 — 17 December 2026

Initial build.

- Define a sequence of tools, explicit inputs and an autonomy policy in Python.
- Route among registered choices with a synchronous model adapter or offline test double.
- Pause for a named reviewer, resume after restart and reject duplicate decisions.
- Store state in SQLite and export ordered JSON action records.
- Run offline invoice, leave and document examples with synthetic data.

Provider contracts are tested with simulated clients. External effects require
host-side idempotency and identity checks.
