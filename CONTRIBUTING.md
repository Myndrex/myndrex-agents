# Local development

Use Python 3.11 or later with Git. The repository deliberately contains no
customer assets, local configuration or hosted service credentials. Use invented
inputs in every test. Do not push, publish or share this private build.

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
python scripts/verify_release.py dist/myndrex_agents-0.1.0-py3-none-any.whl
```

The release check creates a new virtual environment, installs the local wheel
without contacting a package index, verifies the import location, runs the suite
and launches the three examples independently. It copies no package source into
the test directory. It discards the environment afterwards.

The hosted workflow is configured for Python 3.11 through 3.14 on pushes and
pull requests. Those checks require a configured private repository. The local
hook still runs without one.

## Review before committing

Keep policy separate from business logic. Bump Tool.revision if callback
behaviour changes. Include a test for the failure path and update the change log
for any public API change. Check the staged diff for sensitive material. The
hook blocks selected local file types and cannot detect every possible secret.
