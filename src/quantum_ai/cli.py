"""Minimal local CLI for explicit founder-controlled setup."""
from __future__ import annotations

import argparse
import getpass
import sys

from .siwc import SIWCError, login
from .vexa import store_local_vexa_key


def main() -> int:
    parser = argparse.ArgumentParser(prog="quantum-ai")
    sub = parser.add_subparsers(dest="command", required=True)

    auth = sub.add_parser("auth", help="Manage ChatGPT plan connection")
    auth_sub = auth.add_subparsers(dest="auth_command", required=True)
    auth_sub.add_parser("login", help="Sign in with ChatGPT and explicitly authorize plan usage")

    vexa = sub.add_parser("vexa", help="Configure the local meeting capture service")
    vexa_sub = vexa.add_subparsers(dest="vexa_command", required=True)
    vexa_sub.add_parser("configure-key", help="Save a local self-hosted Vexa key in the OS credential vault")

    args = parser.parse_args()
    if args.command == "auth" and args.auth_command == "login":
        print("Quantum-AI will open OpenAI sign-in in your browser.")
        print("This requests explicit ChatGPT plan-use permission; identity sign-in alone is insufficient.")
        print("No API key or other model will be used.")
        try:
            result = login()
        except SIWCError as exc:
            print(f"Authorization not completed: {exc}", file=sys.stderr)
            return 2
        print("ChatGPT connection validated.")
        print(f"Account: {result.email or 'email not supplied'}")
        print("Plan-use scope granted: yes")
        print("Credentials stored in the OS credential vault; tokens were not printed.")
        return 0

    if args.command == "vexa" and args.vexa_command == "configure-key":
        value = getpass.getpass("Local self-hosted Vexa API key: ")
        try:
            store_local_vexa_key(value)
        except Exception as exc:
            print(f"Vexa key was not saved: {type(exc).__name__}", file=sys.stderr)
            return 2
        print("Vexa key stored in the OS credential vault.")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
