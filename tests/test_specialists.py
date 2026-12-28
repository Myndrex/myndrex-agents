import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Obj
from unittest.mock import Mock

from myndrex_agents import (
    Agent,
    Anthropic,
    Approval,
    Offline,
    OpenAI,
    Policy,
    Runner,
    StateError,
    Step,
    Tool,
)
from myndrex_agents.observability import Meter, Rates
from myndrex_agents.orchestration import Specialist, team


class SpecialistTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.intake = Specialist(
            Agent(
                "intake",
                (
                    Step("secret", Tool("read", lambda d: d["input"]), ("input",)),
                    Step("summary", Tool("count", lambda d: len(d["secret"])), ("secret",)),
                ),
                Policy(("read", "count")),
            ),
            ("input",),
            ("summary",),
        )
        self.send = Specialist(
            Agent(
                "outbox",
                (Step("receipt", Tool("send", lambda d: self.calls.append(d)), ("summary",)),),
                Policy(approvals=(Approval("send", "Alex"),)),
            )
        )

    def test_persisted_handoff_and_changed_team(self):
        plan = team("team", self.intake, self.send)
        with TemporaryDirectory() as directory:
            db = Path(directory) / "review.db"
            with Runner(plan, database=db) as app:
                run = app.start({"input": "abcd"})
                self.assertEqual(run.pending.arguments, {"summary": 4})
                self.assertEqual(self.calls, [])
            changed = replace(self.intake, exports=("secret", "summary"))
            with Runner(team("team", changed, self.send), database=db) as app:
                with self.assertRaises(StateError):
                    app.get(run.id)
            with Runner(plan, database=db) as app:
                result = app.decide(
                    run.id, actor="Alex", reference=run.pending.reference, approve=True
                )
                self.assertEqual(result.status, "completed")
                self.assertEqual(self.calls, [{"summary": 4}])
                self.assertNotIn("abcd", app.export(run.id))

    def test_cross_agent_read_must_be_exported(self):
        for members in (
            (self.intake, self.intake),
            (self.send, self.intake),
            (replace(self.intake, exports=()), self.send),
            (replace(self.intake, exports=("missing",)),),
            (self.intake, replace(self.send, inputs=("summary",))),
            (self.intake, replace(self.send, inputs=("extra",))),
        ):
            with self.assertRaises(ValueError):
                team("team", *members)


class MeterTests(unittest.TestCase):
    def test_tokens_and_cost(self):
        client = Mock()
        usage = Obj(input_tokens=200, output_tokens=50)
        client.responses.create.return_value = Obj(
            status="completed", output_text="result", usage=usage
        )
        client.messages.create.return_value = Obj(
            stop_reason="end_turn", content=[Obj(type="text", text="result")], usage=usage
        )
        for adapter in (OpenAI(client, "example"), Anthropic(client, "example")):
            meter = Meter(adapter, rates=Rates(2, 10))
            self.assertEqual(meter.complete("sensitive"), "result")
            trace = meter.traces[0]
            self.assertTrue(trace.success)
            self.assertGreaterEqual(trace.elapsed_ms, 0)
            self.assertAlmostEqual(trace.estimated_cost, 0.0009)
            self.assertEqual(json.loads(meter.export())[0]["input_tokens"], 200)
            self.assertNotIn("sensitive", meter.export())
            self.assertNotIn("result", meter.export())

    def test_failed_call_and_bounded_history(self):
        class Broken:
            def complete(self, prompt):
                raise OSError("sensitive")

        meter = Meter(Broken())
        with self.assertRaises(OSError):
            meter.complete("private")
        self.assertFalse(meter.traces[0].success)
        self.assertNotIn("sensitive", meter.export())
        meter = Meter(Offline("reply"), capacity=1)
        meter.complete("one")
        meter.complete("two")
        self.assertEqual(len(meter.traces), 1)
        self.assertIsNone(meter.traces[0].estimated_cost)
        with self.assertRaises(ValueError):
            Meter(Broken(), capacity=0)
        with self.assertRaises(ValueError):
            Rates(-1, 5)
