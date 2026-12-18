#!/usr/bin/env bash
set -euo pipefail

# Safe local bootstrap for the current checkout. Does not install Docker,
# download speech/model assets, modify Vexa, touch user databases or spend money.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-}"
if [[ -z "$PYTHON_BIN" ]]; then
  for candidate in python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      version="$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
      if "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3,11))'; then
        PYTHON_BIN="$candidate"
        break
      fi
    fi
  done
fi

if [[ -z "$PYTHON_BIN" ]]; then
  echo "Python 3.11+ is required. Install it from python.org or Homebrew, then rerun." >&2
  exit 2
fi

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(sys.version_info < (3,11))'; then
  echo "The selected Python interpreter must be Python 3.11 or newer. Nothing was installed." >&2
  exit 2
fi

"$PYTHON_BIN" - <<'PY'
import shutil
import sys
print(f"Python: {sys.version.split()[0]}")
usage = shutil.disk_usage(".")
free_gib = usage.free / (1024 ** 3)
print(f"Free disk: {free_gib:.2f} GiB")
if free_gib < 1.0:
    raise SystemExit("At least 1 GiB free disk is required for the Python environment; nothing was installed.")
PY

VENV="$ROOT/.venv"
if [[ -e "$VENV" && ! -x "$VENV/bin/python" ]]; then
  echo "An incomplete .venv exists at $VENV. Refusing to replace or delete it." >&2
  exit 2
fi

if [[ ! -x "$VENV/bin/python" ]]; then
  "$PYTHON_BIN" -m venv "$VENV"
fi

VENV_PY="$VENV/bin/python"
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -e '.[reports,mail]'

# Verify the installed entry point without relying on shell PATH activation.
"$VENV/bin/quantum-ai" --help >/dev/null
"$VENV_PY" - <<'PY'
import importlib.metadata
import sys
from pathlib import Path
dist = importlib.metadata.distribution("quantum-ai")
print(f"Installed Quantum-AI {dist.version}")
print(f"Python: {sys.executable}")
print(f"CLI: {Path(sys.executable).parent / 'quantum-ai'}")
PY

echo
echo "Bootstrap complete. Activate the environment with:"
echo "  source .venv/bin/activate"
echo "Then run:"
echo "  quantum-ai --help"
echo "  PYTHONPATH=src python -m unittest discover -s tests -v"
