"""Run tests against an export of the Git index without installing dependencies."""

import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="agent-index-") as folder:
        root = Path(folder)
        subprocess.run(
            ["git", "checkout-index", "--all", "--prefix=" + root.as_posix() + "/"],
            check=True,
        )
        for item in root.rglob("*"):
            if item.name.startswith(".env") or item.suffix.lower() in {
                ".pem",
                ".key",
                ".p12",
                ".sqlite",
                ".db",
            }:
                raise SystemExit(
                    "Remove local configuration, private material or state from the index."
                )
        if not (root / "tests/test_package.py").is_file():
            raise SystemExit("Package test missing from staged tree.")
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-S",
                "-c",
                "import sys, unittest; sys.path.insert(0, 'src'); "
                "unittest.main(module=None, argv=['tests','discover','-s','tests'])",
            ],
            cwd=root,
            check=True,
        )


if __name__ == "__main__":
    main()
