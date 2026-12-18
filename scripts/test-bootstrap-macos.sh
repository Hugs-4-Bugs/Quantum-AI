#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/project/scripts" "$TMP/bin"
cp "$ROOT/scripts/bootstrap-macos.sh" "$TMP/project/scripts/"
cp "$ROOT/pyproject.toml" "$TMP/project/"
cd "$TMP/project"

cat > "$TMP/bin/fake-python" <<'PY'
#!/usr/bin/env python3
import pathlib
import sys

args = sys.argv[1:]
root = pathlib.Path.cwd()
if args == ["-m", "venv", str(root / ".venv")]:
    bindir = root / ".venv" / "bin"
    bindir.mkdir(parents=True, exist_ok=True)
    python = bindir / "python"
    python.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    python.chmod(0o755)
    cli = bindir / "quantum-ai"
    cli.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    cli.chmod(0o755)
    raise SystemExit(0)
if args == ["-"]:
    raise SystemExit(0)
if args == ["-c", "import sys; raise SystemExit(sys.version_info < (3,11))"]:
    raise SystemExit(0)
if args == ["-c", 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")']:
    print("3.11")
    raise SystemExit(0)
raise SystemExit(0)
PY
chmod +x "$TMP/bin/fake-python"

PYTHON_BIN="$TMP/bin/fake-python" bash scripts/bootstrap-macos.sh
test -x .venv/bin/python
test -x .venv/bin/quantum-ai

# Incomplete environments must remain untouched.
rm -f .venv/bin/python
printf 'founder-data\n' > .venv/marker
before="$(cat .venv/marker)"
set +e
PYTHON_BIN="$TMP/bin/fake-python" bash scripts/bootstrap-macos.sh >/dev/null 2>&1
code=$?
set -e
test "$code" -eq 2
test "$(cat .venv/marker)" = "$before"

echo "PASS: bootstrap creates the CLI and preserves an incomplete pre-existing venv."

# An explicit interpreter override must not bypass the Python 3.11 minimum.
mkdir -p "$TMP/old-project/scripts"
cp "$ROOT/scripts/bootstrap-macos.sh" "$TMP/old-project/scripts/"
cp "$ROOT/pyproject.toml" "$TMP/old-project/"
cat > "$TMP/bin/fake-python-310" <<'SH'
#!/bin/sh
if [ "${1:-}" = "-c" ]; then
  exit 1
fi
exit 0
SH
chmod +x "$TMP/bin/fake-python-310"
(
  cd "$TMP/old-project"
  set +e
  PYTHON_BIN="$TMP/bin/fake-python-310" bash scripts/bootstrap-macos.sh >/dev/null 2>&1
  code=$?
  set -e
  test "$code" -eq 2
  test ! -e .venv
)
echo "PASS: explicit Python overrides below 3.11 are rejected before creating .venv."
