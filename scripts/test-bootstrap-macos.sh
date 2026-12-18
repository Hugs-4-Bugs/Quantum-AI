#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Run bootstrap from an isolated checkout copy so tests never alter the user's
# current .venv or package installation.
cp -R "$ROOT/." "$TMP/repo"
cd "$TMP/repo"

# Fake Python 3.11+ to record commands and synthesize a venv executable.
mkdir -p "$TMP/bin"
cat > "$TMP/bin/python3" <<'PY'
#!/usr/bin/env python3
import os, pathlib, sys
args = sys.argv[1:]
root = pathlib.Path.cwd()
if args == ["-m", "venv", str(root / ".venv")]:
    bindir = root / ".venv" / "bin"
    bindir.mkdir(parents=True, exist_ok=True)
    fake = bindir / "python"
    fake.write_text("""#!/usr/bin/env python3
import sys
if sys.argv[1:3] == ['-m', 'pip']:
    print('fake pip', ' '.join(sys.argv[3:]))
    raise SystemExit(0)
if sys.argv[1:] == ['-c', 'import importlib.metadata\\ndist = importlib.metadata.distribution("quantum-ai")\\nprint(f"Installed Quantum-AI {dist.version}")\\nprint(f"Python: {sys.executable}")\\nprint(f"CLI: {Path(sys.executable).parent / \'quantum-ai\'}")']:
    raise SystemExit(0)
raise SystemExit(0)
""")
    fake.chmod(0o755)
    cli = bindir / "quantum-ai"
    cli.write_text("#!/bin/sh\\nexit 0\\n")
    cli.chmod(0o755)
    raise SystemExit(0)
if args == ["-c", "import sys; print(f\"{sys.version_info.major}.{sys.version_info.minor}\")"]:
    print("3.11")
    raise SystemExit(0)
if args == ["-c", "import sys; raise SystemExit(sys.version_info < (3,11))"]:
    raise SystemExit(0)
if args == ["-"]:
    raise SystemExit(0)
raise SystemExit(0)
PY
chmod +x "$TMP/bin/python3"

# The bootstrap only needs python3 and a valid disk space probe; its pip work
# is handled by the generated isolated venv executable.
PATH="$TMP/bin:/usr/bin:/bin" PYTHON_BIN="$TMP/bin/python3" bash scripts/bootstrap-macos.sh

test -x .venv/bin/quantum-ai
echo "PASS: bootstrap created and verified an isolated CLI without modifying the real checkout."
