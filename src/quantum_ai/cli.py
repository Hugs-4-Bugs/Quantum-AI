"""Minimal local CLI for explicit founder-controlled SIWC authorization."""
from __future__ import annotations

import argparse
import getpass
import sys

from .siwc import SIWCError, login


def main() -> int:
    parser = argparse.ArgumentParser(prog="quantum-ai")
    sub = parser.add_subparsers(dest="command", required=True)
    auth = sub.add_parser("auth", help="Manage ChatGPT plan connection")
    auth_sub = auth.add_subparsers(dest="auth_command", required=True)
    auth_sub.add_parser("login", help="Sign in with ChatGPT and explicitly authorize plan usage")
    args = parser.parse_args()
    if args.command == "auth" and args.auth_command == "login":
        print("Quantum-AI will open OpenAI sign-in in your browser.")
        print("This asks permission for ChatGPT plan usage; identity sign-in alone is not enough.")
        print("No API key or other model will be used.")
        try:
            result = login()
        except SIWCError as exc:
            print(f"Authorization not completed: {exc}", file=sys.stderr)
            return 2
        print("ChatGPT connection validated.")
        print(f"Account: {result.email or 'email not supplied'}")
        print(f"Plan-use scope granted: yes")
        print("Tokens stored in the operating-system credential store; never print or copy them.")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
