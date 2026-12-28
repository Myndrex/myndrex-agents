import json
import unittest
from unittest.mock import Mock

from myndrex_agents import Agent, Offline, Policy, Runner, Step
from myndrex_agents.classification import Classifier
from myndrex_agents.evaluation import Case, evaluate
from myndrex_agents.guardrails import Guarded, ValidationError, check_text, parse_object, redact
from myndrex_agents.intelligence import Field, extract
from myndrex_agents.retrieval import Index, Passage


class GuardTests(unittest.TestCase):
    def test_redaction_before_and_after_model(self):
        provider = Mock()
        provider.complete.return_value = "test@example.invalid +000 000 000 000"
        self.assertEqual(
            Guarded(provider).complete("reach me@example.invalid"), "[email] [number]"
        )
        provider.complete.assert_called_once_with("reach [email]")
        self.assertEqual(redact("INV-007 for 19"), "INV-007 for 19")
        self.assertEqual(Guarded(Offline("123456789"), mask=False).complete("ok"), "123456789")

    def test_bounds(self):
        provider = Mock()
        with self.assertRaises(ValidationError):
            Guarded(provider, max_input=3).complete("long")
        provider.complete.assert_not_called()
        with self.assertRaises(ValidationError):
            Guarded(Offline("abc"), max_output=1).complete("a")
        for text in (" ", "x\0", "x\ud800"):
            with self.assertRaises(ValidationError):
                check_text(text)

    def test_no_coercion_or_ambiguous_json(self):
        for reply in (
            '{"a":1,"a":2}',
            '{"a":true}',
            '{"a":1,"other":0}',
            '{"a":"1"}',
            "{}",
            "[]",
            '{"a":1} trailing',
            '{"a":null}',
        ):
            with self.subTest(reply=reply), self.assertRaises(ValidationError):
                parse_object(reply, {"a": int})
        for reply in ('{"a":NaN}', '{"a":1e999}'):
            with self.assertRaises(ValidationError):
                parse_object(reply, {"a": float})
        self.assertEqual(parse_object('{"a":false}', {"a": bool}), {"a": False})


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.passages = [
            Passage("A", "إجازة لمدة ١٤ يوما"),
            Passage("B", "travel receipts"),
            Passage("C", "travel policy for staff"),
        ]
        self.index = Index(self.passages, aliases={"السفر": "travel"})

    def test_normalization_and_ranking(self):
        self.assertEqual(self.index.answer("الإجَــازَة 14"), self.passages[0])
        self.assertEqual(self.index.answer("السفر"), self.passages[1])
        self.assertEqual(self.index.answer("travel staff"), self.passages[2])
        self.assertEqual(len(self.index.search("travel", k=1)), 1)
        self.assertIsNone(self.index.answer("travel red green", min_overlap=0.75))
        self.assertEqual(Index([]).search("travel"), [])
        tied = Index([Passage("B", "text"), Passage("A", "text")])
        self.assertEqual(tied.answer("text").source, "A")

    def test_model_sees_only_retrieved_passages(self):
        model = Mock()
        self.assertIsNone(self.index.answer("absent", model=model))
        model.complete.assert_not_called()
        model.complete.return_value = '{"choice":2}'
        self.assertEqual(self.index.answer("travel", model=model), self.passages[2])
        self.assertEqual(
            json.loads(model.complete.call_args.args[0])["passages"],
            [p.text for p in self.passages[1:]],
        )
        self.assertIsNone(self.index.answer("travel", model=Offline('{"choice":0}')))
        for choice in ("3", "-1", "true", '"injected"'):
            with self.assertRaises(ValidationError):
                self.index.answer("travel", model=Offline('{"choice":' + choice + "}"))

    def test_generated_citation_is_bound_to_retrieved_text(self):
        reply = {"answer": "File receipts", "choice": 1, "quote": "receipts"}
        answer = self.index.generate("travel", Offline(json.dumps(reply)))
        self.assertEqual(answer.citation, Passage("B", "receipts"))
        self.assertEqual(answer.text, reply["answer"])
        report = evaluate(
            [Case("generated", "travel", "B")],
            lambda _: answer,
            sources={"B": "travel receipts"},
        )
        self.assertEqual(report.correct, 1)
        for choice in (0, 2, 3):
            with self.assertRaises(ValidationError):
                self.index.generate("travel", Offline(json.dumps(dict(reply, choice=choice))))
        self.assertIsNone(self.index.generate("travel", Offline("null")))
        self.assertIsNone(self.index.generate("unknown", Offline("invalid")))

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            Index(self.passages * 2)
        with self.assertRaises(ValueError):
            Index([], aliases={"two words": "a"})
        with self.assertRaises(ValueError):
            self.index.search("travel", k=0)

    def test_score_grounding_separately(self):
        cases = [
            Case("ok", "1", "A"),
            Case("wrong", "2", "A"),
            Case("bad", "3", "A"),
            Case("unknown", "4", None),
        ]
        predictions = {
            "1": Passage("A", "cat"),
            "2": Passage("B", "dog"),
            "3": Passage("A", "fiction"),
        }
        report = evaluate(cases, predictions.get, sources={"A": "cat", "B": "dog"})
        self.assertEqual(report.accuracy, 0.5)
        self.assertEqual(report.failures, ("wrong", "bad"))
        self.assertEqual(report.unsupported, ("bad",))
        self.assertEqual(report.abstained, 1)
        for items in ([], cases * 2):
            with self.assertRaises(ValueError):
                evaluate(items, lambda _: None)
        with self.assertRaises(ValueError):
            evaluate(cases, predictions.get)
        with self.assertRaises(ValueError):
            evaluate(cases, lambda _: "A", sources={"A": "cat"})


class DocumentTests(unittest.TestCase):
    schema = {"total": Field(("Total", "المبلغ"), r"\d+", 1, 1000)}

    def test_evidence_and_model_agreement(self):
        result = extract("Invoice\nالمبلغ: ٢٠", self.schema, model=Offline('{"total":"٢٠"}'))
        self.assertEqual(result.values, {"total": 20})
        self.assertEqual(result.lines, {"total": 2})
        with self.assertRaises(ValidationError):
            extract("Total: 70", self.schema, model=Offline('{"total":"700"}'))

    def test_fail_before_inference(self):
        model = Mock()
        for document in (
            "missing",
            "Total: 5\nالمبلغ: 5",
            "Total: 0",
            "Total: 1001",
            "Total: invalid",
            "Total: ",
        ):
            with self.subTest(document=document), self.assertRaises(ValidationError):
                extract(document, self.schema, model=model)
        model.complete.assert_not_called()
        with self.assertRaises(ValidationError):
            Field(("N",), ".+", 1).parse("x")
        with self.assertRaises(ValueError):
            extract("Total: 1", {})
        with self.assertRaises(ValueError):
            extract("Total: 1", {**self.schema, "extra": Field(("total",), "x")})

    def test_classifier_as_workflow_step(self):
        model = Classifier([("parcel shipped", "dispatch"), ("invoice paid", "payment")])
        tool = model.tool("route", "body", revision="2")
        plan = Agent("routing", (Step("category", tool, ("body",)),), Policy(("route",)))
        with Runner(plan) as runner:
            self.assertEqual(runner.start({"body": "new parcel"}).data["category"], "dispatch")
            self.assertIsNone(runner.start({"body": "unknown"}).data["category"])
        self.assertIsNone(model.predict("shipped paid", threshold=0).label)
        self.assertIsNone(model.predict("invoice", threshold=0.99).label)
        self.assertEqual(model.predict("invoice paid").matched_terms, 2)
        with self.assertRaises(ValueError):
            model.predict("text", threshold=2)
        for data in ([("one", "a")], [("the", "a")]):
            with self.assertRaises(ValueError):
                Classifier(data)
