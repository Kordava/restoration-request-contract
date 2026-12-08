# Restoration Request Contract

A digital archivist can send the same restoration request from a web form or a workbook. The synthetic request for scan-3 with a blue linen background queues the same job from both sources.

[Run and verify the demo](#run-and-verify-the-demo)

## Run and verify the demo

Verified on Linux with CPython 3.12.3, pip 24.0, and setuptools 80.9.0. For manual use, run `restoration-request-contract --port 8080` and open http://127.0.0.1:8080/. The printed address marks readiness. Press Ctrl+C to stop. The build interpreter needs setuptools 68 or newer.

Start in the checkout root in Bash. Install a wheel into a temporary environment and run the demo from outside the checkout.

```bash
PROJECT="$(pwd)"
RUN_DIR="$(mktemp -d)"
python3.12 -m pip wheel --no-build-isolation --no-deps --wheel-dir "$RUN_DIR" .
python3.12 -m venv "$RUN_DIR/venv"
. "$RUN_DIR/venv/bin/activate"
python -m pip install --no-index --no-deps "$RUN_DIR"/*.whl
cd "$RUN_DIR"
```

```bash
python "$PROJECT/tests/test_cli.py"
```

## Engineering decision

Each input adapter maps its own field representation to the same draft. The queue receives only a validated configuration, so the replace mode enforces the same source and background requirements for an HTML form and an XLSX row.

See the [implementation](src/restoration_request_contract.py) and the [regression tests](tests/test_cli.py).

## Run the tests

Run the full suite from the same temporary directory with its environment active.

```bash
python -m unittest discover -s "$PROJECT/tests" -v
```
