# Function reference

Import workflow names from `myndrex_agents`. See the [developer guide](capabilities.md)
for classification, retrieval, extraction, teams, evaluation and monitoring.
A step name, tool name, agent name or input reference must be an ASCII Python
identifier. Use JSON-compatible data with string object keys and finite numbers.

## Define an agent

| Call | Behaviour |
|---|---|
| `Tool(name, call, revision="1")` | Wrap a trusted function accepting one input dictionary and returning JSON data. Change the revision whenever the implementation changes. |
| `Step(name, tool, reads=(), alternatives=(), instruction="")` | Pass only the named top-level values. Save the result under `name`. For routing, provide both alternatives and an instruction. |
| `Approval(tool, person)` | Require a specific case-sensitive principal for one tool. Use the same identifier as the host's authenticated identity system. |
| `Policy(automatic=(), approvals=())` | Declare each permitted tool once. A tool must be either automatic or gated. |
| `Agent(name, steps, policy, revision="")` | Validate the plan before starting. Steps must have unique output names. Only earlier results may be consumed. Change the revision when the plan's behaviour changes. |
| `agent.fingerprint` | Digest of the declared plan, input bindings, routing instructions, tool names, revisions and permissions. |

If a tool occurs in multiple steps, reuse the same Tool object. No tools may be
omitted from the policy and no extra grants are accepted. Missing grants raise
`PermissionError`. Conflicting rules and invalid workflows raise `ValueError`.

## Run and review

| Call | Result |
|---|---|
| `Runner(agent, database=":memory:", model=None)` | A synchronous context manager. Supply a file path for persistent reviews. Use one runner per thread. |
| `runner.start(data)` | A new Run. Required inputs are checked before dispatch. Existing input names cannot collide with outputs. |
| `runner.get(run_id)` | A detached Run with id, status, data and optional pending Review. Unknown IDs raise `KeyError`. |
| `runner.decide(run_id, actor=…, reference=…, approve=…)` | Verify the authenticated principal, current reference and boolean decision. Continue or reject. |
| `runner.export(run_id)` | Ordered JSON array of event objects with seq, run_id, at (UTC), kind and detail. |
| `runner.close()` | Release the database connection. The context manager does this automatically. |

A Review contains tool, person, arguments and reference. Retain the reference
shown to the reviewer. Rejecting a request ends that run. A wrong principal
raises `PermissionError`. A stale, repeated or incompatible decision raises
`StateError`. Both leave the pending action unchanged if still waiting.
Tool or routing exceptions during a run produce a failed Run. Inspect status
before using results. The export reports the exception class without its message.

To write a record in your own protected directory, use
`Path("events.json").write_text(runner.export(run.id), encoding="utf-8")`
with `Path` imported from `pathlib`. Handle the export as private data.

## Select a model

The Model protocol requires `complete(prompt: str) -> str`. A routed step asks
for exactly one of its registered names. The response is stripped of outer
whitespace. An unknown choice fails the step. The model cannot add a new tool,
change the arguments, or grant permission.

- `Offline("shipping")` always returns the supplied name. It performs no inference.
- `OpenAI(client, model)` uses an existing synchronous Responses client.
- `Anthropic(client, model)` uses an existing synchronous Messages client.

For example, in the [intake workflow](../examples/document_intake.py), pass
`model=OpenAI(configured_client, model_id)` or
`model=Anthropic(configured_client, model_id)` to Runner. The host provides the
matching provider SDK, configured client, model identifier and timeout policy.
The runner calls a model for routed steps. Tools can also call models directly.
No provider SDK is required for offline use.
Incomplete or empty responses raise ModelError when calling an adapter directly.
The default suite tests the provider contracts using local stand-ins.

Both provider adapters offer `complete_with_usage(prompt)` returning a
`Completion` with text and optional input and output token counts.
`stream(prompt)` yields provisional text fragments. Consume the iterator to
completion to detect failure or truncation. Close it if you stop reading early.
The runner uses complete responses for tool selection.
