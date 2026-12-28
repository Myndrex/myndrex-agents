# Working with models and evidence

Use the [workflow API](api.md) for decisions and actions. The modules below
also work independently. The examples use fictional data.

## Route a document locally

`classification.Classifier(samples)` trains a multinomial Naive Bayes
classifier from pairs of text and label. Supply at least two labels. The
classifier uses word counts, class frequencies and Laplace smoothing.

- `predict(text, threshold=0.65)` returns a label, an uncalibrated probability
  and the number of matched tokens. Unknown vocabulary, ties and low scores
  yield a `None` label. Decide what to do with those cases explicitly.
- `tool(name, field, revision="1", threshold=0.65)` wraps classification as a
  workflow tool. Supply a revision and change it after retraining or changing
  the threshold. A prediction never grants permission to act.

Use representative training data, hold out separate cases and check the cost
of false positives before choosing a threshold. The [quickstart](../README.md)
uses four short training samples so it can run immediately.

## Retrieve and cite evidence

```python
from myndrex_agents.retrieval import Index, Passage

index = Index(
    [Passage("T1", "Submit travel receipts within 14 days.")],
    aliases={"إيصالات": "receipts", "السفر": "travel"},
)
passage = index.answer("إيصالات السفر")
assert passage and passage.source == "T1"
assert index.answer("parking permit") is None
```

Build one index for the passages a caller may read. Each passage needs a
unique source ID. The in-memory BM25 search scans the corpus, normalises
Arabic marks and digits, and maps individual terms through optional aliases.
Cross-language matches depend on vocabulary you supply. There is no automatic
translation or embedding service.

| Method | Behaviour |
|---|---|
| `search(question, k=3, min_overlap=0.0)` | Rank passages sharing at least one term. The overlap threshold is the required fraction of distinct search terms. |
| `answer(question, model=None, k=3, min_overlap=0.5)` | Return the best whole passage or `None`. A supplied model may select a candidate or abstain. |
| `generate(question, model, k=3, min_overlap=0.5)` | Return an `Answer` with `text`, `citation.source` and `citation.text`, or `None` on abstention. |

Pass options by keyword. With no candidates the library skips inference.
Generated replies must select a retrieved passage and quote a substring of
it exactly. Invalid replies raise `ValidationError`. A genuine quote can still
be irrelevant or contradicted by the answer. Evaluate that separately.

## Extract labelled fields

```python
from myndrex_agents.intelligence import Field, extract

fields = {"total": Field(("Total", "المبلغ"), r"\d+", minimum=1, maximum=500)}
result = extract("Invoice\nالمبلغ: ٣٠٠", fields)
assert result.values == {"total": 300}
assert result.lines == {"total": 2}
```

Use one label and value per line separated by a colon. Field patterns must
match the entire value. Either integer bound enables conversion to an integer.
Otherwise values remain strings. Missing, repeated and out-of-range values
fail before inference. With `model=adapter`, the adapter's proposed strings
must agree with the normalised source values. Supply plain text after any
OCR or PDF processing. See [invoice checks](../examples/document_review.py)
for an independent arithmetic check.

## Delegate a decision

`orchestration.team(name, *members)` compiles ordered
`Specialist(agent, inputs=(), exports=())` definitions into one agent.
Declare original input names in `inputs` and share selected step results in
`exports`. A later specialist can read an earlier export by declaring it in
a step's `reads`. Give specialists, steps and tools distinct names across the
team. Every tool keeps its original policy.

In [procurement](../examples/procurement.py), pricing exports totals, compliance
exports eligible references and the buyer combines them. The buyer cannot
read undeclared raw inputs. Only the final order needs approval. Reopening a
pending action requires the same team plan, including its handoffs. All
callbacks share a process and the host can read the complete run.

## Bound model calls and inspect usage

```python
from myndrex_agents import Offline
from myndrex_agents.guardrails import Guarded, parse_object
from myndrex_agents.observability import Meter, Rates

meter = Meter(Offline('{"choice":1}'), rates=Rates(input=1, output=2))
model = Guarded(meter, max_input=2000, max_output=200)
choice = parse_object(model.complete("Pick a candidate"), {"choice": int})
assert choice == {"choice": 1}
assert meter.traces[-1].estimated_cost is None
```

Replace the fixed reply with a configured [provider adapter](api.md#select-a-model)
for inference. The rates above are illustrative amounts per million tokens.
`Meter` keeps the last 100 calls by default. Set `capacity` to change this.
`export()` returns JSON containing elapsed milliseconds, completion status,
reported token counts and an estimate when rates and both counts are available.
A successful provider call can still fail later validation. The estimate
excludes provider-specific adjustments such as caching.

`guardrails.check_text` rejects blank, oversized and selected invalid text.
`redact` masks common email addresses and phone-like numbers. `Guarded` applies
these operations to requests and replies. Masking can change identifiers and
quotes. Prepare the source data first when you need exact comparisons.
`parse_object` accepts exactly the declared scalar fields and rejects duplicate
keys, implicit type conversions and non-finite numbers. Apply domain checks
after parsing. Read the [security notes](../SECURITY.md) before connecting a tool.

## Measure behaviour

Run `python examples/benchmark.py` to reproduce the [offline cases](../examples/benchmark.py).
The script exits with an error if any expected outcome changes.

| Check | Positive cases | Expected abstentions | What counts as success |
|---|---:|---:|---|
| Classification | 5 | 3 | Expected label or abstention |
| Retrieval | 4 | 2 | Expected source and exact passage text, or abstention |

Use `evaluation.evaluate(cases, predict, sources=...)` with your own
`Case(name, query, expected)` records. For routing, return a label or `None`
and omit `sources`. For citations, supply a source ID to text mapping and
return a `Passage`, an `Answer` or `None`. The report gives accuracy,
abstention count, failed case names and unsupported quote cases. Accuracy
includes correct abstentions. This checks source choice and quote provenance.
It does not grade the meaning of a generated answer.

See [optional provider checks](../CONTRIBUTING.md#optional-provider-checks)
for the separate live test using fictional prompts.
