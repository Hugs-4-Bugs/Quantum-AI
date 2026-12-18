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
    fake = bindir / "python"
    fake.write_text("#!/bin/sh\\nexit 0\\n")
    fake.chmod(0o755)
    cli = bindir / "quantum-ai"
    cli.write_text("#!/bin/sh\\nexit 0\\n")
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

# Incomplete existing environments must be preserved, never replaced.
rm -f .venv/bin/python
mkdir -p .venv/bin
printf 'founder-data\n' > .venv/marker
before="$(cat .venv/marker)"
set +e
PYTHON_BIN="$TMP/bin/fake-python" bash scripts/bootstrap-macos.sh >/dev/null 2>&1
code=$?
set -e
test "$code" -eq 2
test "$(cat .venv/marker)" = "$before"

echo "PASS: bootstrap creates CLI, and refuses to replace an incomplete virtualenv."
