# Local development

Use Python 3.11 or later with Git. Use fictional inputs in tests and examples.
Keep customer data, local configuration and provider credentials out of Git.

## Edit and test

Run these commands in the project root. The hook tests the staged files in a
temporary folder. It uses only Python's standard library and Git. A new clone
needs the hook configuration once.

```shell
git config core.hooksPath .githooks
python -I -B scripts/check_staged.py
```

For interactive development, create a virtual environment outside the checkout
or use an existing development environment. Install the source with
`python -m pip install -e .`. For a fully offline installation of the packaged
version, follow the [README](README.md).

The quality checks use Ruff, mypy, coverage, build, setuptools and wheel.
Run in a development environment containing these tools.

```shell
python -m ruff check src tests examples scripts
python -m ruff format --check src tests examples scripts
python -m mypy src examples scripts
python -m coverage run -m unittest discover -s tests
python -m coverage report -m --fail-under=90
python -m build --no-isolation
python scripts/verify_release.py dist/myndrex_agents-0.2.0-py3-none-any.whl
```

The release check creates a new virtual environment, installs the local wheel
without contacting a package index, verifies the import location, runs the suite
and launches six examples and the benchmark independently. It copies no package source into
the test directory. It discards the environment afterwards.

The hosted workflow is configured for Python 3.11 through 3.14 on pushes and
pull requests. The local hook also works offline.

## Optional provider checks

Install the wheel and the openai and anthropic Python SDKs into a separate
environment. Supply OPENAI_API_KEY and ANTHROPIC_API_KEY through the local
process environment only. Set OPENAI_MODEL and ANTHROPIC_MODEL to select
models available to the account. Keep all provider settings outside Git.

Run `python -I scripts/check_providers.py --live` only with approval for
billable calls. Each configured provider receives one fictional classification
request. The script checks the selected tool waits for review and runs exactly
once after a simulated approval. Missing credentials or failures produce a
nonzero exit. Neither response text nor exception messages are printed.
This check is excluded from CI and the default offline suite.

To test a single provider, add `--provider anthropic` or `--provider openai`.
Add `--documents` for two more billable requests per provider. The script
checks a cited answer and verifies extracted values against labelled text.
It prints elapsed time and reported token counts for successful calls.

## Review before committing

Keep policy separate from business logic. Bump Tool.revision if callback
behaviour changes. Include a test for the failure path and update the change log
for any public API change. Check the staged diff for sensitive material. The
hook blocks selected local file types and cannot detect every possible secret.
