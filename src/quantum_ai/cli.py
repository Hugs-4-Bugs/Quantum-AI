"""Minimal local CLI for explicit founder-controlled setup."""
from __future__ import annotations

import argparse
import getpass
import sys

from .siwc import SIWCError, connection_status, login, logout
from .vexa import store_local_vexa_key
from .report_export import ReportExportError, export_report, load_report_json


def main() -> int:
    parser = argparse.ArgumentParser(prog="quantum-ai")
    sub = parser.add_subparsers(dest="command", required=True)

    auth = sub.add_parser("auth", help="Manage ChatGPT plan connection")
    auth_sub = auth.add_subparsers(dest="auth_command", required=True)
    auth_sub.add_parser("login", help="Sign in with ChatGPT and explicitly authorize plan usage")
    auth_sub.add_parser("status", help="Show local connection status without network access")
    auth_sub.add_parser("logout", help="Remove this app's local ChatGPT credentials")

    google = sub.add_parser("google", help="Connect and inspect Google Meet using founder authorization")
    google_sub = google.add_subparsers(dest="google_command", required=True)
    google_sub.add_parser("auth-login", help="Authorize read-only Google Meet access")
    google_sub.add_parser("auth-logout", help="Remove local Google Meet credentials")
    resolve = google_sub.add_parser("resolve", help="Resolve a meeting URL to its active conference record")
    resolve.add_argument("--meeting-url", required=True)

    meeting = sub.add_parser("meeting", help="Run an explicitly delegated capture-only meeting")
    meeting_sub = meeting.add_subparsers(dest="meeting_command", required=True)
    capture = meeting_sub.add_parser("capture", help="Capture a consented transcript and export a founder report")
    capture.add_argument("--meeting-url", required=True)
    capture.add_argument("--meeting-title", required=True)
    capture.add_argument("--meeting-started-at", required=True, help="ISO-8601 timestamp with timezone")
    capture.add_argument("--duration-minutes", type=int, default=60)
    capture.add_argument("--poll-interval-seconds", type=int, default=3)
    capture.add_argument("--output", required=True, help="New report path; existing files are never overwritten")
    capture.add_argument("--format", required=True, choices=("docx", "pdf"))

    report = sub.add_parser("report", help="Create a private meeting report file")
    report_sub = report.add_subparsers(dest="report_command", required=True)
    export = report_sub.add_parser("export", help="Export validated report JSON to DOCX or PDF")
    export.add_argument("--input", required=True, help="Path to report JSON")
    export.add_argument("--format", required=True, choices=("docx", "pdf"))
    export.add_argument("--output", required=True, help="New output path; existing files are never overwritten")

    audio = sub.add_parser("audio", help="Inspect and use local audio devices")
    audio_sub = audio.add_subparsers(dest="audio_command", required=True)
    audio_sub.add_parser("devices", help="List microphone and speaker devices")
    speak = audio_sub.add_parser("speak", help="Synthesize offline with macOS speech and play to a local device")
    speak.add_argument("--text", required=True)
    speak.add_argument("--device", type=int, default=None, help="Output device index from 'audio devices'")

    vexa = sub.add_parser("vexa", help="Configure the local meeting capture service")
    vexa_sub = vexa.add_subparsers(dest="vexa_command", required=True)
    vexa_sub.add_parser("configure-key", help="Save a local self-hosted Vexa key in the OS credential vault")

    args = parser.parse_args()
    if args.command == "auth" and args.auth_command == "status":
        try:
            status = connection_status()
        except SIWCError as exc:
            print(f"Could not inspect connection: {exc}", file=sys.stderr)
            return 2
        if not status["connected"]:
            print("ChatGPT connection: not connected")
            if status.get("issue"):
                print(f"Local status: {status['issue']}")
            return 0
        print("ChatGPT connection: connected")
        print(f"Account: {status.get('email') or 'email not supplied'}")
        print(f"Plan-use permission: {'enabled' if status['plan_usage_enabled'] else 'not enabled'}")
        print(f"Token expiry (Unix): {status.get('expires_at') or 'unknown'}")
        print("Status is local metadata only; entitlement and token validity were not checked with OpenAI.")
        return 0

    if args.command == "auth" and args.auth_command == "logout":
        try:
            removed = logout()
        except SIWCError as exc:
            print(f"Local disconnect failed: {exc}", file=sys.stderr)
            return 2
        print("Local ChatGPT credentials removed." if removed else "No local ChatGPT connection was present.")
        print("This does not remotely revoke the OAuth grant. Manage app access in ChatGPT settings.")
        return 0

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

    if args.command == "google" and args.google_command == "auth-login":
        from .google_oauth import GoogleTokenProvider
        client_id = input("Google OAuth Desktop client ID: ").strip()
        client_secret = getpass.getpass("Google OAuth client secret: ")
        try:
            provider = GoogleTokenProvider(client_id, client_secret)
            print(provider.login())
        except Exception as exc:
            print(f"Google authorization not completed: {exc}", file=sys.stderr)
            return 2
        return 0

    if args.command == "google" and args.google_command == "auth-logout":
        from .google_oauth import SERVICE, ACCOUNT, _secure_vault
        import keyring
        try:
            _secure_vault()
            keyring.delete_password(SERVICE, ACCOUNT)
        except keyring.errors.PasswordDeleteError:
            pass
        except Exception as exc:
            print(f"Google local disconnect failed: {type(exc).__name__}", file=sys.stderr)
            return 2
        print("Local Google Meet credentials removed. Remote Google OAuth grant was not revoked.")
        return 0

    if args.command == "google" and args.google_command == "resolve":
        from .google_oauth import GoogleTokenProvider
        from .google_meet_conference import GoogleMeetConferenceDiscovery
        import os
        client_id = os.environ.get("QUANTUM_GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.environ.get("QUANTUM_GOOGLE_CLIENT_SECRET", "")
        if not client_id or not client_secret:
            print("Set QUANTUM_GOOGLE_CLIENT_ID and QUANTUM_GOOGLE_CLIENT_SECRET first.", file=sys.stderr)
            return 2
        try:
            provider = GoogleTokenProvider(client_id, client_secret)
            result = GoogleMeetConferenceDiscovery(provider.access_token).discover_active(args.meeting_url)
        except Exception as exc:
            print(f"Conference discovery failed: {exc}", file=sys.stderr)
            return 2
        print(f"Space: {result.space_name}")
        print(f"Active conference: {result.conference_record_name}")
        print(f"Started: {result.start_time or 'not supplied'}")
        return 0

    if args.command == "meeting" and args.meeting_command == "capture":
        from .capture_runner import CaptureCommandError, run_capture_command
        try:
            run_capture_command(meeting_url=args.meeting_url, meeting_title=args.meeting_title,
                meeting_started_at=args.meeting_started_at, duration_minutes=args.duration_minutes,
                poll_interval_seconds=args.poll_interval_seconds, output_path=args.output, file_format=args.format)
        except CaptureCommandError as exc:
            print(f"Meeting capture failed: {exc}", file=sys.stderr)
            return 2
        return 0

    if args.command == "report" and args.report_command == "export":
        try:
            report_data = load_report_json(args.input)
            output = export_report(report_data, args.output, args.format)
        except ReportExportError as exc:
            print(f"Report export failed: {exc}", file=sys.stderr)
            return 2
        print(f"Private {args.format.upper()} report created: {output}")
        return 0

    if args.command == "audio" and args.audio_command == "devices":
        from .macos_audio import MacOSAudioHost, MacOSAudioError
        try:
            devices = MacOSAudioHost.list_devices()
        except MacOSAudioError as exc:
            print(f"Audio device discovery failed: {exc}", file=sys.stderr)
            return 2
        for device in devices:
            print("{}: {} (input={}, output={}, default_rate={})".format(
                device["index"], device["name"], device["max_input_channels"],
                device["max_output_channels"], device["default_samplerate"]))
        if not devices:
            print("No audio devices were reported.")
        return 0

    if args.command == "audio" and args.audio_command == "speak":
        from .macos_tts import MacOSSpeech, MacOSTTSError
        try:
            MacOSSpeech().speak(args.text, device=args.device)
        except MacOSTTSError as exc:
            print(f"Local speech failed: {exc}", file=sys.stderr)
            return 2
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
