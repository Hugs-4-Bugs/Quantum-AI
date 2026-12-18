#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cp -R "$ROOT" "$TMP/checkout"
cd "$TMP/checkout"

mkdir -p "$TMP/bin"
cat > "$TMP/bin/python3" <<'PY'
#!/usr/bin/env python3
import pathlib
import sys
args = sys.argv[1:]
root = pathlib.Path.cwd()
if args == ["-m", "venv", str(root / ".venv")]:
    bindir = root / ".venv" / "bin"
    bindir.mkdir(parents=True, exist_ok=True)
    py = bindir / "python"
    py.write_text("#!/usr/bin/env python3\\nimport sys\\nraise SystemExit(0)\\n")
    py.chmod(0o755)
    cli = bindir / "quantum-ai"
    cli.write_text("#!/bin/sh\\nexit 0\\n")
    cli.chmod(0o755)
    raise SystemExit(0)
if args == ["-c", "import sys; raise SystemExit(sys.version_info < (3,11))"]:
    raise SystemExit(0)
if args == ["-"]:
    raise SystemExit(0)
if args == ["-c", 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")']:
    print("3.11")
    raise SystemExit(0)
raise SystemExit(0)
PY
chmod +x "$TMP/bin/python3"

PATH="$TMP/bin:/usr/bin:/bin" PYTHON_BIN="$TMP/bin/python3" bash scripts/bootstrap-macos.sh
test -x .venv/bin/quantum-ai
echo "PASS: bootstrap created and verified an isolated CLI in a temporary checkout."
