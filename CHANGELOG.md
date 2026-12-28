# Change log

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
