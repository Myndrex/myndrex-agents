import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import Mock

from myndrex_agents import Agent, Approval, Offline, Policy, Runner, StateError, Step, Tool


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.trace = []
        self.a = Tool("read", lambda args: args["amount"] * 2)
        self.b = Tool("issue", lambda args: self.trace.append(args.copy()) or "done")
        self.agent = Agent(
            "invoice",
            (
                Step("total", self.a, ("amount",)),
                Step("receipt", self.b, ("total",)),
            ),
            Policy(("read",), (Approval("issue", "Alex"),)),
        )
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.file = Path(self.directory.name) / "state.sqlite"

    def open(self):
        return Runner(self.agent, database=self.file)

    def wait(self):
        with self.open() as runner:
            return runner.start({"amount": 125, "internal": "omit-from-tools"})

    def test_restart_and_replay(self):
        run = self.wait()
        self.assertEqual(run.status, "waiting")
        self.assertEqual(run.pending.arguments, {"total": 250})
        self.assertEqual(self.trace, [])
        run.pending.arguments["total"] = 7
        with self.open() as runner:
            decision = dict(actor="Alex", reference=run.pending.reference, approve=True)
            result = runner.decide(run.id, **decision)
            self.assertEqual(result.status, "completed")
            self.assertEqual(result.data["receipt"], "done")
            self.assertEqual(self.trace, [{"total": 250}])
            with self.assertRaises(StateError):
                runner.decide(run.id, **decision)
            records = runner.export(run.id)
            self.assertNotIn("omit-from-tools", records)
            self.assertEqual(
                [e["kind"] for e in json.loads(records)],
                [
                    "started",
                    "step_started",
                    "dispatch",
                    "step_completed",
                    "step_started",
                    "waiting",
                    "approved",
                    "resumed",
                    "dispatch",
                    "step_completed",
                    "completed",
                ],
            )

    def test_wrong_person_stale_reference_rejection(self):
        run = self.wait()
        with self.open() as r:
            for actor, ref, error in [
                ("Sam", run.pending.reference, PermissionError),
                ("Alex", "old", StateError),
            ]:
                with self.assertRaises(error):
                    r.decide(run.id, actor=actor, reference=ref, approve=True)
            with self.assertRaises(TypeError):
                r.decide(run.id, actor="Alex", reference=run.pending.reference, approve="false")
            result = r.decide(
                run.id, actor="Alex", reference=run.pending.reference, approve=False
            )
            self.assertEqual(result.status, "rejected")
            with self.assertRaises(StateError):
                r.decide(run.id, actor="Alex", reference=run.pending.reference, approve=True)
            self.assertEqual(self.trace, [])
            with self.assertRaises(KeyError):
                r.get("missing")

    def test_changed_handler_revision(self):
        run = self.wait()
        other = replace(
            self.agent,
            steps=(
                self.agent.steps[0],
                Step("receipt", replace(self.b, revision="2"), ("total",)),
            ),
        )
        with Runner(other, database=self.file) as r, self.assertRaises(StateError):
            r.decide(run.id, actor="Alex", reference=run.pending.reference, approve=True)

    def test_concurrent_decisions(self):
        run = self.wait()
        barrier = Barrier(2, timeout=5)

        def decide(_):
            with self.open() as r:
                barrier.wait()
                try:
                    return r.decide(
                        run.id, actor="Alex", reference=run.pending.reference, approve=True
                    ).status
                except StateError:
                    return "blocked"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(decide, range(2)), ["completed", "blocked"])
        self.assertEqual(len(self.trace), 1)

    def test_two_gates_require_different_references(self):
        agent = replace(
            self.agent,
            policy=Policy(approvals=(Approval("read", "Alex"), Approval("issue", "Alex"))),
        )
        with Runner(agent) as r:
            first = r.start({"amount": 3})
            second = r.decide(
                first.id, actor="Alex", reference=first.pending.reference, approve=True
            )
            self.assertNotEqual(first.pending.reference, second.pending.reference)
            with self.assertRaises(StateError):
                r.decide(
                    first.id, actor="Alex", reference=first.pending.reference, approve=True
                )
            self.assertEqual(self.trace, [])

    def test_routed_tool_is_bound_to_approval(self):
        alt = Tool("skip", lambda _: None)
        step = Step("receipt", alt, ("total",), (self.b,), "Choose issue or skip")
        agent = replace(
            self.agent,
            steps=(self.agent.steps[0], step),
            policy=Policy(("read", "skip"), self.agent.policy.approvals),
        )
        with self.assertRaises(ValueError):
            Runner(agent)
        with Runner(agent, model=Offline("unknown")) as r:
            self.assertEqual(r.start({"amount": 2}).status, "failed")
        model = Mock()
        model.complete.return_value = "issue"
        with Runner(agent, model=model) as r:
            run = r.start({"amount": 2})
            self.assertEqual(run.status, "waiting")
            model.complete.return_value = "skip"
            r.decide(run.id, actor="Alex", reference=run.pending.reference, approve=True)
            self.assertEqual(self.trace, [{"total": 4}])
            model.complete.assert_called_once()

    def test_failure_does_not_leak_details_or_continue(self):
        def fail(_):
            raise RuntimeError("private input")

        agent = replace(
            self.agent, steps=(Step("total", Tool("read", fail)), self.agent.steps[1])
        )
        with Runner(agent) as r:
            run = r.start({})
            self.assertEqual(run.status, "failed")
            self.assertNotIn("private input", r.export(run.id))
            self.assertFalse(self.trace)

    def test_bad_inputs_fail_before_dispatch(self):
        with self.open() as r:
            for data in [{}, {"amount": 2, "total": 5}, {"amount": float("nan")}, []]:
                with self.assertRaises((TypeError, ValueError)):
                    r.start(data)

    def test_invalid_plans(self):
        checks = [
            lambda: Policy(("read", "read")),
            lambda: Policy(("read",), (Approval("read", "Alex"),)),
            lambda: Approval("read", "*"),
            lambda: Tool("bad name", str),
            lambda: Tool("test", None),
            lambda: Step("s", self.a, ("x", "x")),
            lambda: Step("s", self.a, alternatives=(self.a,)),
            lambda: Step("s", self.a, alternatives=(self.b,)),
            lambda: replace(self.agent, steps=()),
            lambda: replace(self.agent, steps=tuple(reversed(self.agent.steps))),
            lambda: replace(self.agent, policy=Policy(("read",))),
            lambda: replace(self.agent, policy=Policy(("read", "issue", "other"))),
            lambda: replace(
                self.agent, steps=(Step("x", self.a), Step("y", Tool("read", str)))
            ),
        ]
        for check in checks:
            with self.subTest(check=check), self.assertRaises((PermissionError, ValueError)):
                check()
