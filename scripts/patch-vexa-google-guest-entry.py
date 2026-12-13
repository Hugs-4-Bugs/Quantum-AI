#!/usr/bin/env python3
"""Retired: anonymous Vexa guest-entry patching is prohibited by ADR-0025."""
import sys

def main() -> int:
    print(
        "REFUSED: the anonymous guest-entry overlay is historical and not approved for runtime. "
        "Do not patch or build it. Use the authenticated Compose implementation tracked by issues #58-#61.",
        file=sys.stderr,
    )
    return 2

if __name__ == "__main__":
    raise SystemExit(main())
