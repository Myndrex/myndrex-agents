import unittest
from types import SimpleNamespace as Obj
from unittest.mock import Mock

from myndrex_agents import Anthropic, ModelError, Offline, OpenAI


class ConnectorTests(unittest.TestCase):
    def test_openai(self):
        client = Mock()
        adapter = OpenAI(client, "test-model")
        client.responses.create.return_value = Obj(status="completed", output_text=" accept ")
        self.assertEqual(adapter.complete("choose"), "accept")
        client.responses.create.assert_called_once_with(
            model="test-model", input="choose", store=False
        )
        client.responses.create.return_value = Obj(status="incomplete")
        with self.assertRaises(ModelError):
            adapter.complete("choose")

    def test_anthropic(self):
        client = Mock()
        adapter = Anthropic(client, "test-model")
        client.messages.create.return_value = Obj(
            stop_reason="end_turn", content=[Obj(type="text", text="yes"), Obj(type="other")]
        )
        self.assertEqual(adapter.complete("choose"), "yes")
        client.messages.create.return_value = Obj(stop_reason="end_turn", content=[])
        with self.assertRaises(ModelError):
            adapter.complete("choose")
        client.messages.create.return_value = Obj(stop_reason="truncated")
        with self.assertRaises(ModelError):
            adapter.complete("choose")

    def test_offline(self):
        self.assertEqual(Offline("triage").complete("choose"), "triage")
