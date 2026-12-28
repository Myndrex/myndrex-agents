"""Install a wheel into a new environment and test from a source-free directory."""

import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = (
    "invoice_approval",
    "leave_request",
    "document_intake",
    "policy_search",
    "procurement",
    "document_review",
    "benchmark",
)


def verify(wheel: Path) -> None:
    wheel = wheel.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="agent-release-") as folder:
        base = Path(folder)
        env = base / "venv"
        checks = base / "checks"
        checks.mkdir()
        venv.EnvBuilder(with_pip=True).create(env)
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        for directory in ("examples", "tests"):
            shutil.copytree(
                ROOT / directory,
                checks / directory,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
        shutil.copyfile(ROOT / "README.md", checks / "README.md")

        # Pass only OS settings. Ignore Python user paths, package indexes and caches.
        keep = {
            "PATH",
            "HOME",
            "TMP",
            "TEMP",
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "USERPROFILE",
            "LANG",
        }
        clean = {k: v for k, v in os.environ.items() if k.upper() in keep}
        clean["PIP_CONFIG_FILE"] = os.devnull

        def execute(*args: str) -> None:
            subprocess.run(
                [str(python), "-I", "-B", "-X", "utf8", *args],
                cwd=checks,
                env=clean,
                check=True,
            )

        execute(
            "-m",
            "pip",
            "--isolated",
            "--disable-pip-version-check",
            "--no-cache-dir",
            "install",
            "--no-index",
            "--no-deps",
            str(wheel),
        )
        execute("-m", "pip", "check")
        execute(
            "-c",
            "import sys, pathlib, importlib.metadata as md, myndrex_agents as a; "
            "assert sys.prefix != sys.base_prefix; "
            "assert pathlib.Path(a.__file__).resolve().is_relative_to(pathlib.Path(sys.prefix).resolve()); "
            "assert md.version('myndrex-agents') == a.__version__ == '0.2.0'; "
            "print('Verified installed wheel', a.__version__, 'on Python', sys.version.split()[0])",
        )
        execute("-m", "unittest", "discover", "-s", "tests", "-v")
        for example in EXAMPLES:
            print(f"Running {example}", flush=True)
            execute(str(Path("examples") / f"{example}.py"))
        print("Clean installation, tests, six examples and benchmark passed.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Provide exactly one local .whl path.")
    verify(Path(sys.argv[1]))
