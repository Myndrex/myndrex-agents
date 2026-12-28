# Execution model

The root package exports the workflow API. Import the optional capabilities
from their own modules. All modules run in the host process.

| Module | Responsibility |
|---|---|
| workflow | Immutable tool, step, policy and agent definitions. Checks grants and computes plan fingerprints. |
| runtime | Steps through a plan, selects permitted tools, checks decisions and dispatches callbacks. |
| models | One text interface with offline, OpenAI and Anthropic implementations. |
| records | SQLite transactions for current state and ordered events. |
| orchestration | Compile ordered specialist handoffs into one plan with a shared approval lifecycle. |
| classification | Learn local text categories from labelled examples and abstain on uncertain inputs. |
| retrieval | Rank passages with BM25 and check the source of a generated quote. |
| intelligence | Validate labelled fields against source lines and optional model proposals. |
| guardrails | Limit text, mask selected contact patterns and validate JSON replies. |
| observability | Record bounded model call metadata and optional cost estimates. |
| evaluation | Compare predicted routes, source identifiers and abstentions with expected outcomes. |

## One action, one approval

1. Validate all required inputs. Record a new run and its plan fingerprint.
2. Select the step's declared inputs. A fixed step uses its single handler. A routed step asks the model for one allowed name.
3. For an automatic tool, log dispatch and invoke it. For a gated tool, store the selected action and pause before invocation.
4. Bind the review to the run, plan, step position, selected tool, reviewer and arguments. A changed revision invalidates the plan.
5. In a SQLite write transaction, verify the pending decision and consume it once. Concurrent decisions cannot both dispatch the action.
6. After approval, dispatch the stored choice without asking the model again. Store the result and completion event together. Continue to the next step.

## Run states

| State | What the host should do |
|---|---|
| running | A step is in progress. If the worker stopped, reconcile effects before taking further action. |
| waiting | Present the stored arguments to the assigned reviewer. Reopen the same database with the same plan after a restart. |
| rejected | Terminal. The pending handler did not run. |
| failed | Terminal. Review events and downstream effects before starting another run. |
| completed | Terminal. Read the outputs from the run data. |

## Failure boundaries

Callbacks run outside SQLite transactions. A process can stop after a remote
service acts but before the result is persisted. This release deliberately
avoids automatic retries and does not promise exactly-once remote effects.
Use downstream idempotency and reconcile any interrupted dispatch. The SDK
resumes waiting reviews only. It has no background worker or distributed queue.

For a new provider implement Model. For a new business operation supply a Tool.
Keep customer policy, user authentication and integrations in the host.
