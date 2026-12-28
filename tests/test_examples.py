"""Exercise the README and the same scripts that developers receive."""

import contextlib
import io
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class ExampleTests(unittest.TestCase):
    def launch(self, name):
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            patch(
                "socket.socket.connect", side_effect=AssertionError("Unexpected network access")
            ),
        ):
            runpy.run_path(str(ROOT / "examples" / f"{name}.py"), run_name="__main__")
        return output.getvalue()

    def test_invoice(self):
        output = self.launch("invoice_approval")
        self.assertIn("completed | Recorded INV-017 for AED 1250", output)
        self.assertIn("waiting > approved > resumed > dispatch", output)

    def test_leave(self):
        self.assertIn("rejected | 0 bookings | balance 3 days", self.launch("leave_request"))

    def test_intake(self):
        self.assertIn("completed | PS-108 | dispatch", self.launch("document_intake"))

    def test_policy_search(self):
        out = self.launch("policy_search")
        self.assertIn("[HR-2-AR]", out)
        self.assertIn("[TR-4]", out)
        self.assertIn("No supporting passage", out)

    def test_procurement(self):
        out = self.launch("procurement")
        self.assertIn("waiting Mira", out)
        self.assertIn("Simulated order for Q1", out)

    def test_document_review(self):
        self.assertIn(
            "invoice INV-27 | AED 300 | source line 5", self.launch("document_review")
        )

    def test_benchmark(self):
        out = self.launch("benchmark")
        self.assertIn("routes: 8/8", out)
        self.assertIn("citations: 6/6", out)

    def test_quickstart(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        snippet = readme.split("```python\n", 1)[1].split("```", 1)[0]
        self.assertLess(len(snippet.splitlines()), 15)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(snippet, "README.md", "exec"), {})
        self.assertEqual(output.getvalue().strip(), "completed finance")
