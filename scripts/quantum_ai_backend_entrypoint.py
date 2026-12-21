"""PyInstaller entrypoint for the embedded Quantum-AI dashboard backend."""
from quantum_ai.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
