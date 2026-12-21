"""PyInstaller entrypoint for the embedded Quantum-AI dashboard backend."""
from quantum_ai.mac_keychain_proxy import install_bundled_backend
from quantum_ai.cli import main

install_bundled_backend()


if __name__ == "__main__":
    raise SystemExit(main())
