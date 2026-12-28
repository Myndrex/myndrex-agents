import unittest
from types import SimpleNamespace as Obj
from unittest.mock import MagicMock, Mock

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
        self.assertEqual(list(Offline("demo").stream("choose")), ["demo"])

    def test_openai_stream_requires_completion(self):
        client = MagicMock()
        adapter = OpenAI(client, "test")
        events = client.responses.create.return_value
        delta = Obj(type="response.output_text.delta", delta="hello")
        done = Obj(type="response.completed")
        events.__enter__.return_value = [Obj(type="response.created"), delta, done]
        self.assertEqual(list(adapter.stream("prompt")), ["hello"])
        client.responses.create.assert_called_once_with(
            model="test", input="prompt", store=False, stream=True
        )
        events.__exit__.assert_called_once()
        for parts in ([done], [delta], [delta, Obj(type="response.incomplete"), done]):
            events.__enter__.return_value = parts
            with self.assertRaises(ModelError):
                list(adapter.stream("prompt"))

    def test_anthropic_stream_rejects_truncation(self):
        client = MagicMock()
        adapter = Anthropic(client, "test")
        manager = client.messages.stream.return_value
        stream = manager.__enter__.return_value
        stream.text_stream = ["a", " b"]
        stream.get_final_message.return_value = Obj(stop_reason="end_turn")
        self.assertEqual("".join(adapter.stream("prompt")), "a b")
        manager.__exit__.assert_called_once()
        stream.get_final_message.return_value = Obj(stop_reason="max_tokens")
        with self.assertRaises(ModelError):
            list(adapter.stream("prompt"))

    def test_close_stream_releases_connection(self):
        client = MagicMock()
        manager = client.messages.stream.return_value
        manager.__enter__.return_value.text_stream = ["first", "second"]
        stream = Anthropic(client, "test").stream("prompt")
        self.assertEqual(next(stream), "first")
        stream.close()
        manager.__exit__.assert_called_once()
