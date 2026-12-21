"""PyInstaller entrypoint for the embedded Quantum-AI dashboard backend."""
from __future__ import annotations

import sys

from quantum_ai.mac_keychain_proxy import install_bundled_backend


def _run_internal_keychain_health_probe() -> int:
    """Read one allowlisted record without ever printing its value."""
    try:
        from quantum_ai.mac_keychain_proxy import QuantumAIKeychainBackend

        backend = QuantumAIKeychainBackend.from_environment()
        value = backend.get_password("quantum-ai-google-meet", "founder")
        print(
            "PASS: signed Keychain helper reached the helper-only XPC broker; "
            f"allowlisted record found={value is not None}"
        )
        return 0
    except Exception as exc:
        print(
            "FAIL: signed helper-to-Keychain XPC probe failed "
            f"({type(exc).__name__})",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    install_bundled_backend()
    if sys.argv[1:] == ["--internal-keychain-health-probe"]:
        raise SystemExit(_run_internal_keychain_health_probe())
    raise SystemExit(__import__("quantum_ai.cli", fromlist=["main"]).main())
