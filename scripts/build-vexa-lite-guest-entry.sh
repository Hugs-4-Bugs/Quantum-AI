#!/usr/bin/env bash
set -euo pipefail
echo "REFUSED: the anonymous Vexa Lite guest-entry image is retired and must not be built or activated." >&2
echo "Use the authenticated Compose implementation tracked by issues #58-#61." >&2
exit 2
