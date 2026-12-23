"""Minimal local CLI for explicit founder-controlled setup."""
from __future__ import annotations
import argparse
import json
import getpass
import os
import sys
from .siwc import SIWCError, connection_status, login, logout
from .vexa import store_local_vexa_key
from .report_export import ReportExportError, default_report_output_path, export_report, load_report_json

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
    google_sub.add_parser("auth-logout", help="Remove local Google credentials")
    google_sub.add_parser("calendar-sync", help="Read-only sync of the connected Google Calendar")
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
    capture.add_argument("--transcript-startup-timeout-seconds", type=int, default=120,
                          help="Maximum wait for the first finalized transcript segment")
    capture.add_argument("--output", default=None, help="Optional report path; defaults to the private dashboard report directory")
    capture.add_argument("--format", required=True, choices=("docx", "pdf"))
    report = sub.add_parser("report", help="Create a private meeting report file")
    report_sub = report.add_subparsers(dest="report_command", required=True)
    export = report_sub.add_parser("export", help="Export validated report JSON to DOCX or PDF")
    export.add_argument("--input", required=True, help="Path to report JSON")
    export.add_argument("--format", required=True, choices=("docx", "pdf"))
    export.add_argument("--output", default=None, help="Optional output path; defaults to the private dashboard report directory")
    correct = report_sub.add_parser("correct", help="Founder-review and correct one classified evidence item into a new private JSON artifact")
    correct.add_argument("--input", required=True, help="Private source report JSON")
    correct.add_argument("--output", required=True, help="New output JSON path in an owner-private directory; existing files are never overwritten")
    correct.add_argument("--source-ref", required=True, help="Exact evidence reference to correct")
    correct.add_argument("--kind", required=True, choices=(
        "fact", "participant_assertion", "hypothesis", "inference",
        "request", "decision", "commitment", "open_question",
    ))
    correct.add_argument("--founder-note", required=True, help="Why this correction/classification was confirmed")
    correct.add_argument("--replacement", default=None, help="Optional replacement wording; omit to change classification only")
    audio = sub.add_parser("audio", help="Inspect and use local audio devices")
    audio_sub = audio.add_subparsers(dest="audio_command", required=True)
    audio_sub.add_parser("devices", help="List microphone and speaker devices")
    devices = audio_sub.choices["devices"]
    devices.add_argument("--json", action="store_true", help="Print machine-readable device capability JSON")
    devices.set_defaults(json=False)
    speak = audio_sub.add_parser("speak", help="Synthesize offline with macOS speech and play to a local device")
    speak.add_argument("--text", required=True)
    speak.add_argument("--device", type=int, default=None, help="Output device index from 'audio devices'")
    route = audio_sub.add_parser("route-check", help="Validate a candidate virtual audio loopback device")
    route.add_argument("--output-device", type=int, required=True, help="Quantum-AI playback device index")
    route.add_argument("--meet-input-device", type=int, required=True, help="Device index selected as Google Meet microphone")
    route.add_argument("--json", action="store_true", help="Print machine-readable route diagnostics")
    route.set_defaults(json=False)
    loopback = audio_sub.add_parser("loopback-test", help="Run a short local virtual-device round-trip diagnostic; does not test Google Meet")
    loopback.add_argument("--output-device", type=int, required=True)
    loopback.add_argument("--input-device", type=int, required=True)
    loopback.add_argument("--seconds", type=float, default=2.0)

    acceptance = sub.add_parser("acceptance", help="Run a read-only founder-side readiness and acceptance preflight")
    acceptance_sub = acceptance.add_subparsers(dest="acceptance_command", required=True)
    acceptance_preflight = acceptance_sub.add_parser("preflight", help="Check local Compose, Google identity, Whisper network and audio devices without changing them")
    acceptance_preflight.add_argument("--vexa-dir", default=str(__import__("pathlib").Path.home() / ".local/share/quantum-ai/vexa-compose-v0.12.28"))
    acceptance_preflight.add_argument("--stt-container", default="vexa-lite-whisper")

    vexa = sub.add_parser("vexa", help="Configure the self-hosted meeting capture service")
    vexa_sub = vexa.add_subparsers(dest="vexa_command", required=True)
    vexa_sub.add_parser("configure-key", help="Save the API key printed by your self-hosted Vexa Docker stack")
    vexa_sub.add_parser("verify-local-stt", help="Verify Vexa uses the local Docker STT container")
    vexa_sub.add_parser("doctor", help="Verify local Vexa API authentication and local STT connectivity")
    auth_preflight = vexa_sub.add_parser("authenticated-preflight", help="Read-only validate the pinned authenticated Vexa Compose deployment")
    auth_preflight.add_argument("--vexa-dir", required=True, help="Path to the separate Vexa v0.12.28 source checkout")
    compose_stt = vexa_sub.add_parser("compose-stt-preflight", help="Read-only verify spawned-bot local STT network configuration; does not prove live bot connectivity")
    compose_stt.add_argument("--vexa-dir", required=True, help="Path to the separate Vexa v0.12.28 source checkout")
    compose_stt.add_argument("--stt-container", default="vexa-lite-whisper", help="Existing local Whisper container name")
    compose_storage = vexa_sub.add_parser("compose-storage-preflight", help="Read-only verify Compose storage and userdata prefix isolation before Google login")
    compose_storage.add_argument("--vexa-dir", required=True, help="Path to the separate Vexa v0.12.28 source checkout")
    mail = sub.add_parser("mail", help="Read-only Hostinger mailbox intelligence")
    mail_sub = mail.add_subparsers(dest="mail_command", required=True)
    mail_sub.add_parser("status", help="Check local mailbox configuration without connecting")
    mail_sub.add_parser("auth-save", help="Store Hostinger IMAP password in the macOS Keychain")
    mail_sub.add_parser("auth-remove", help="Remove saved Hostinger IMAP password from the macOS Keychain")
    mail_test = mail_sub.add_parser("test", help="Test read-only IMAPS access without printing message bodies")
    mail_test.add_argument("--since", default=None, help="IMAP date DD-Mon-YYYY; defaults to today")
    mail_test.add_argument("--limit", type=int, default=1)
    mail_catchup = mail_sub.add_parser("catch-up", help="Continue read-only Inbox/Sent backfill until caught up or bounded limit")
    mail_catchup.add_argument("--max-scans", type=int, default=10, help="Maximum scan passes (1-25); cursors resume safely")
    mail_brief = mail_sub.add_parser("brief", help="Build a local founder-reviewed brief from recent mail")
    mail_brief.add_argument("--since", required=True, help="IMAP date DD-Mon-YYYY")
    mail_brief.add_argument("--limit", type=int, default=25)
    mail_brief.add_argument("--meeting-title", required=True)
    mail_brief.add_argument("--query", default="", help="Client/person/company terms to filter mail context")
    mail_brief.add_argument("--include-excerpts", action="store_true", help="Print selected local excerpts; review for sensitive data")
    monitor = sub.add_parser("monitor", help="Run one hourly read-only Calendar and mailbox synchronization")
    monitor_sub = monitor.add_subparsers(dest="monitor_command", required=True)
    monitor_sub.add_parser("once", help="Scan Hostinger Inbox/Sent and sync Google Calendar once")
    dashboard = sub.add_parser("dashboard", help="Open the local-only Quantum-AI operations dashboard")
    dashboard.add_argument("--port", type=int, default=8765)
    meetings = sub.add_parser("meetings", help="Discover, approve and schedule client meetings from read-only email")
    meetings_sub = meetings.add_subparsers(dest="meetings_command", required=True)
    meetings_sync = meetings_sub.add_parser("sync", help="Read recent mail and upsert calendar invitations")
    meetings_sync.add_argument("--since", default=None, help="IMAP date DD-Mon-YYYY; defaults to the last 30 days")
    meetings_sync.add_argument("--limit", type=int, default=100)
    meetings_list = meetings_sub.add_parser("list", help="Show upcoming meetings first; hide past and terminal history by default")
    meetings_list.add_argument("--all", action="store_true", help="Include past, completed, failed and cancelled records")
    meetings_approve = meetings_sub.add_parser("approve", help="Founder-approve one exact meeting event")
    meetings_approve.add_argument("event_key", help="Full event key shown by 'meetings list'")
    meetings_watch = meetings_sub.add_parser("watch", help="Poll mail and run approved meetings at their scheduled time")
    meetings_watch.add_argument("--poll-seconds", type=int, default=30)
    storage_cli = sub.add_parser("storage", help="Inspect and protect local Quantum-AI application data")
    storage_sub = storage_cli.add_subparsers(dest="storage_command", required=True)
    storage_sub.add_parser("verify-app-group", help="Verify the protected App Group migration manifest and copied files")
    migrate = storage_sub.add_parser(
        "migrate-app-group",
        help="Copy and verify legacy local databases, reports and non-secret metadata; never deletes source data",
    )
    migrate.add_argument(
        "--source-data-root",
        default=str(__import__("pathlib").Path.home() / ".local" / "share" / "quantum-ai"),
    )
    migrate.add_argument(
        "--source-config-root",
        default=str(__import__("pathlib").Path.home() / ".config" / "quantum-ai"),
    )
    migrate.add_argument(
        "--confirm-copy-only",
        action="store_true",
        help="Explicitly authorize a copy-only migration; originals are never moved or deleted",
    )

    args = parser.parse_args()
    if args.command == "storage":
        from .storage_migration import (
            StorageMigrationError, migrate_legacy_data, verify_app_group_migration,
        )
        try:
            if args.storage_command == "verify-app-group":
                result = verify_app_group_migration()
            else:
                if not args.confirm_copy_only:
                    print("Migration blocked: pass --confirm-copy-only after reviewing the source and destination.", file=sys.stderr)
                    return 2
                result = migrate_legacy_data(
                    source_data_root=args.source_data_root,
                    source_config_root=args.source_config_root,
                )
        except StorageMigrationError as exc:
            print(f"Protected storage operation failed: {exc}", file=sys.stderr)
            return 2
        print("Protected App Group storage: verified")
        print(f"Files verified: {result['files_verified']}")
        print("Legacy source files were preserved; no move or deletion was performed.")
        return 0
    if args.command == "auth" and args.auth_command == "status":
        try: status = connection_status()
        except SIWCError as exc:
            print(f"Could not inspect connection: {exc}", file=sys.stderr); return 2
        if not status["connected"]:
            print("ChatGPT connection: not connected")
            if status.get("issue"): print(f"Local status: {status['issue']}")
            return 0
        print("ChatGPT connection: connected")
        print(f"Account: {status.get('email') or 'email not supplied'}")
        print(f"Plan-use permission: {'enabled' if status['plan_usage_enabled'] else 'not enabled'}")
        print(f"Token expiry (Unix): {status.get('expires_at') or 'unknown'}")
        print("Status is local metadata only; entitlement and token validity were not checked with OpenAI.")
        return 0
    if args.command == "auth" and args.auth_command == "logout":
        try: removed = logout()
        except SIWCError as exc:
            print(f"Local disconnect failed: {exc}", file=sys.stderr); return 2
        print("Local ChatGPT credentials removed." if removed else "No local ChatGPT connection was present.")
        print("This does not remotely revoke the OAuth grant. Manage app access in ChatGPT settings.")
        return 0
    if args.command == "auth" and args.auth_command == "login":
        print("Quantum-AI will open OpenAI sign-in in your browser.")
        print("This requests explicit ChatGPT plan-use permission; identity sign-in alone is insufficient.")
        print("No API key or other model will be used.")
        try: result = login()
        except SIWCError as exc:
            print(f"Authorization not completed: {exc}", file=sys.stderr); return 2
        print("ChatGPT connection validated.")
        print(f"Account: {result.email or 'email not supplied'}")
        print("Plan-use scope granted: yes")
        print("Credentials stored in the OS credential vault; tokens were not printed.")
        return 0
    if args.command == "google" and args.google_command == "auth-login":
        from .google_oauth import GoogleTokenProvider
        import os
        client_id = os.environ.get("QUANTUM_GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.environ.get("QUANTUM_GOOGLE_CLIENT_SECRET", "")
        if not client_id:
            client_id = input("Google OAuth Desktop client ID: ").strip()
        if not client_secret:
            client_secret = getpass.getpass("Google OAuth client secret: ")
        try:
            provider = GoogleTokenProvider(client_id, client_secret); print(provider.login())
        except Exception as exc:
            print(f"Google authorization not completed: {exc}", file=sys.stderr); return 2
        return 0
    if args.command == "google" and args.google_command == "auth-logout":
        from .google_oauth import SERVICE, ACCOUNT, _secure_vault
        import keyring
        try:
            _secure_vault(); keyring.delete_password(SERVICE, ACCOUNT)
        except keyring.errors.PasswordDeleteError: pass
        except Exception as exc:
            print(f"Google local disconnect failed: {type(exc).__name__}", file=sys.stderr); return 2
        print("Local Google Meet credentials removed. Remote Google OAuth grant was not revoked.")
        return 0
    if args.command == "google" and args.google_command == "calendar-sync":
        from .google_oauth import GoogleTokenProvider
        from .google_calendar import GoogleCalendarSync
        try:
            # Reuse the approved client configuration and refresh token stored by
            # auth-login. Requiring shell variables here made a successful
            # Keychain login unusable from a fresh Terminal/dashboard process.
            provider = GoogleTokenProvider.from_vault()
            provider.verify_identity()
            result = GoogleCalendarSync(provider.access_token).sync()
        except Exception as exc:
            print(f"Google Calendar sync failed: {type(exc).__name__}", file=sys.stderr); return 2
        print(f"Google Calendar sync complete: {result.events_seen} event(s); {result.active_events} active; {result.cancelled_events} cancelled; {'full' if result.full_sync else 'incremental'} sync.")
        print("Read-only metadata is stored locally. No meeting was delegated or joined.")
        return 0
    if args.command == "google" and args.google_command == "resolve":
        from .google_oauth import GoogleTokenProvider
        from .google_meet_conference import GoogleMeetConferenceDiscovery
        try:
            provider = GoogleTokenProvider.from_vault()
            result = GoogleMeetConferenceDiscovery(provider.access_token).discover_active(args.meeting_url)
        except Exception as exc:
            print(f"Conference discovery failed: {type(exc).__name__}", file=sys.stderr); return 2
        print(f"Space: {result.space_name}")
        print(f"Active conference: {result.conference_record_name}")
        print(f"Started: {result.start_time or 'not supplied'}")
        return 0
    if args.command == "meeting" and args.meeting_command == "capture":
        from .capture_runner import CaptureCommandError, run_capture_command
        try:
            run_capture_command(meeting_url=args.meeting_url, meeting_title=args.meeting_title,
                meeting_started_at=args.meeting_started_at, duration_minutes=args.duration_minutes,
                poll_interval_seconds=args.poll_interval_seconds,
                transcript_startup_timeout_seconds=args.transcript_startup_timeout_seconds,
                output_path=args.output or str(default_report_output_path(args.meeting_title, args.format)),
                file_format=args.format)
        except CaptureCommandError as exc:
            print(f"Meeting capture failed: {exc}", file=sys.stderr); return 2
        return 0
    if args.command == "report" and args.report_command == "export":
        try:
            report_data = load_report_json(args.input)
            output_path = args.output or str(default_report_output_path(report_data.meeting_title, args.format))
            output = export_report(report_data, output_path, args.format)
        except ReportExportError as exc:
            print(f"Report export failed: {exc}", file=sys.stderr); return 2
        print(f"Private {args.format.upper()} report created: {output}")
        return 0
    if args.command == "report" and args.report_command == "correct":
        from .report_export import correct_report_json_dict, save_corrected_report_json
        import json
        try:
            from pathlib import Path
            import stat
            source_path = Path(args.input).expanduser()
            if source_path.is_symlink() or not source_path.is_file():
                raise ReportExportError("Source report must be a regular, non-symlink file.")
            source_info = source_path.stat()
            if stat.S_IMODE(source_info.st_mode) & 0o077:
                raise ReportExportError("Source report JSON must have owner-only permissions.")
            if hasattr(os, "getuid") and source_info.st_uid != os.getuid():
                raise ReportExportError("Source report JSON must be owned by the current user.")
            with source_path.open("rb") as stream:
                raw = stream.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ReportExportError("Source report JSON exceeds the 1 MB safety limit.")
            source = json.loads(raw.decode("utf-8"))
            corrected = correct_report_json_dict(
                source, source_ref=args.source_ref, replacement=args.replacement,
                kind=args.kind, founder_note=args.founder_note,
            )
            output = save_corrected_report_json(corrected, args.output)
        except ReportExportError as exc:
            print(f"Report correction failed: {exc}", file=sys.stderr); return 2
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            print("Report correction failed: source JSON could not be read or parsed.", file=sys.stderr); return 2
        print(f"Founder-corrected private JSON report created: {output}")
        print("The source report was not modified; no external sharing occurred.")
        return 0
    if args.command == "audio" and args.audio_command == "devices":
        from .macos_audio import MacOSAudioHost, MacOSAudioError
        import json
        try: devices = MacOSAudioHost.inspect_devices()
        except MacOSAudioError as exc:
            print(f"Audio device discovery failed: {exc}", file=sys.stderr); return 2
        if args.json:
            print(json.dumps(devices, ensure_ascii=False, indent=2))
        else:
            for device in devices:
                print("{}: {} (host_api={}, input={}, output={}, default_rate={})".format(
                    device["index"], device["name"], device["host_api"] or "unknown",
                    device["max_input_channels"], device["max_output_channels"], device["default_samplerate"]))
            if not devices: print("No audio devices were reported.")
        return 0
    if args.command == "audio" and args.audio_command == "route-check":
        from .macos_audio import MacOSAudioHost, MacOSAudioError
        import json
        try:
            route_info = MacOSAudioHost.validate_route_devices(
                output_device=args.output_device,
                meet_input_device=args.meet_input_device,
            )
            if args.json:
                print(json.dumps(route_info, ensure_ascii=False, indent=2))
            else:
                print("Candidate virtual loopback device is present and exposes both directions.")
                print("Device: {} ({})".format(route_info["device_name"], route_info["relationship"]))
                print("Quantum-AI output: {}".format(route_info["output_device"]))
                print("Meet microphone: {}".format(route_info["meet_input_device"]))
                print("Host API: {}; default sample rate: {}".format(route_info["host_api"], route_info["rate"]))
                print("This is an enumeration-only configuration check; verify actual audibility in a consenting test meeting.")
        except MacOSAudioError as exc:
            print(f"Audio route check failed: {exc}", file=sys.stderr); return 2
        return 0
    if args.command == "audio" and args.audio_command == "loopback-test":
        from .macos_audio import MacOSAudioHost, MacOSAudioError
        import math
        import struct
        import time
        try:
            if not 0.5 <= args.seconds <= 5.0:
                raise MacOSAudioError("Test duration must be between 0.5 and 5 seconds.")
            devices = {item["index"]: item for item in MacOSAudioHost.inspect_devices()}
            output = devices.get(args.output_device)
            input_device = devices.get(args.input_device)
            if output is None or input_device is None:
                raise MacOSAudioError("Selected device index is unavailable; rerun audio devices.")
            if not output["output_capable"] or not input_device["input_capable"]:
                raise MacOSAudioError("Selected loopback must expose both output and input channels.")
            if output["name"].strip().casefold() != input_device["name"].strip().casefold():
                raise MacOSAudioError("Input and output must be the same named virtual loopback device.")
            import sounddevice as sd
            sample_rate = 16000
            duration = args.seconds
            samples = int(sample_rate * duration)
            frequency = 440.0
            amplitude = 0.15
            tone = b"".join(
                struct.pack("<h", int(32767 * amplitude * math.sin(2 * math.pi * frequency * n / sample_rate)))
                for n in range(samples)
            )
            received = bytearray()
            try:
                with sd.RawInputStream(samplerate=sample_rate, blocksize=320, dtype="int16",
                                       channels=1, device=args.input_device) as input_stream:
                    with sd.RawOutputStream(samplerate=sample_rate, blocksize=320, dtype="int16",
                                            channels=1, device=args.output_device) as output_stream:
                        written = 0
                        while written < samples:
                            chunk = tone[written * 2:min(samples, written + 320) * 2]
                            output_stream.write(chunk)
                            try:
                                data, overflowed = input_stream.read(320)
                                received.extend(bytes(data))
                                if overflowed:
                                    raise MacOSAudioError("Loopback input overflowed; test result is invalid.")
                            except Exception as exc:
                                raise MacOSAudioError(f"Could not read loopback input ({type(exc).__name__}).") from None
                            written += min(320, samples - written)
            except MacOSAudioError:
                raise
            except Exception as exc:
                message = str(exc).casefold()
                if "permission" in message or "denied" in message:
                    raise MacOSAudioError("macOS denied microphone/audio access. Grant permission in System Settings > Privacy & Security.") from None
                raise MacOSAudioError(f"Loopback stream failed ({type(exc).__name__}); check sample-rate support and selected devices.") from None
            values = struct.unpack("<" + "h" * (len(received) // 2), received[:len(received) // 2 * 2])
            rms = (sum(value * value for value in values) / max(1, len(values))) ** 0.5
            peak = max((abs(value) for value in values), default=0)
            # Project the captured samples onto 440 Hz sine/cosine bases. This
            # accepts arbitrary phase/latency but rejects unrelated ambient audio.
            count = len(values)
            energy = sum(value * value for value in values)
            if count and energy:
                sine = sum(value * math.sin(2 * math.pi * frequency * index / sample_rate)
                           for index, value in enumerate(values))
                cosine = sum(value * math.cos(2 * math.pi * frequency * index / sample_rate)
                             for index, value in enumerate(values))
                tone_ratio = min(1.0, 2.0 * (sine * sine + cosine * cosine) / (count * energy))
            else:
                tone_ratio = 0.0
            print("Local loopback capture finished.")
            print("Device: {}".format(output["name"]))
            print("Samples received: {}".format(len(values)))
            print("Captured RMS: {:.1f} / 32768; peak: {}".format(rms, peak))
            print("Captured 440 Hz tone correlation: {:.3f}".format(tone_ratio))
            print("Local device-path test only; this does not prove Google Meet receives the signal or verify remote audibility.")
            if rms < 20 or peak < 80 or tone_ratio < 0.20:
                print("FAIL: the emitted 440 Hz test tone was not reliably detected. Check virtual-device routing.")
                return 2
            print("PASS: the emitted 440 Hz test tone was detected through the selected loopback device.")
            print("This does not prove Google Meet receives the signal or verify remote audibility.")
            return 0
        except MacOSAudioError as exc:
            print(f"Loopback test failed: {exc}", file=sys.stderr)
            return 2
    if args.command == "audio" and args.audio_command == "speak":
        from .macos_audio import MacOSSayTTS, MacOSAudioError, play_pcm16le
        try:
            speech = MacOSSayTTS()
            play_pcm16le(speech.synthesize(args.text), output_device=args.device, sample_rate=speech.sample_rate)
        except MacOSAudioError as exc:
            print(f"Local speech failed: {exc}", file=sys.stderr); return 2
        return 0
    if args.command == "mail" and args.mail_command == "auth-save":
        import os
        from .mail_intelligence import save_mailbox_password
        mailbox = os.environ.get("QUANTUM_MAIL_ADDRESS", "contact@prabhat.online").strip()
        password = getpass.getpass("Hostinger IMAP password (stored only in macOS Keychain): ")
        try:
            save_mailbox_password(mailbox, password)
        except Exception as exc:
            print(f"Could not store mailbox credential ({type(exc).__name__}).", file=sys.stderr); return 2
        print(f"Hostinger credential stored securely for {mailbox}.")
        return 0
    if args.command == "mail" and args.mail_command == "auth-remove":
        from .mail_intelligence import remove_mailbox_password
        mailbox = os.environ.get("QUANTUM_MAIL_ADDRESS", "contact@prabhat.online").strip()
        try:
            removed = remove_mailbox_password(mailbox)
        except Exception as exc:
            print(f"Could not remove mailbox credential ({type(exc).__name__}).", file=sys.stderr); return 2
        print("Saved Hostinger credential removed." if removed else "No saved Hostinger credential was present.")
        return 0
    if args.command == "mail" and args.mail_command == "catch-up":
        from .mailbox_monitor import HostingerMailboxMonitor
        from .mail_intelligence import MailIntelligenceError
        try:
            result = HostingerMailboxMonitor().scan_until_caught_up(max_scans=args.max_scans)
        except (MailIntelligenceError, ValueError) as exc:
            print(f"Hostinger catch-up failed: {exc}", file=sys.stderr)
            return 2
        except Exception as exc:
            print(f"Hostinger catch-up failed ({type(exc).__name__}).", file=sys.stderr)
            return 2
        print("Hostinger catch-up: {} scan pass(es), {} folder pass(es), {} message(s), {} meeting candidate(s), {} oversized skipped.".format(
            result.scans, result.folders_scanned, result.messages_scanned,
            result.meeting_candidates, result.skipped_oversize))
        print("Backlog: {}".format("remaining — rerun with the saved cursors" if result.backlog else "complete"))
        print("Read-only mode: no message was sent, moved, deleted, flagged or marked as read.")
        return 3 if result.backlog else 0
    if args.command == "mail" and args.mail_command == "status":
        import os
        from .mail_intelligence import mailbox_from_environment, MailIntelligenceError
        mailbox = os.environ.get("QUANTUM_MAIL_ADDRESS", "contact@prabhat.online").strip()
        username = os.environ.get("QUANTUM_MAIL_IMAP_USERNAME", mailbox).strip()
        try:
            mailbox_from_environment()
            configured = True
        except MailIntelligenceError:
            configured = False
        print("Mailbox: {}".format(mailbox))
        print("IMAP endpoint: imap.hostinger.com:993 (TLS)")
        print("Username: {}".format(username))
        print("Credential available from Keychain/process environment: {}".format("yes" if configured else "no"))
        print("Access mode: read-only EXAMINE + BODY.PEEK")
        return 0 if configured else 2
    if args.command == "mail" and args.mail_command in ("test", "brief"):
        from datetime import datetime, timezone
        from .mail_intelligence import (HostingerReadOnlyMailbox, mailbox_from_environment,
                                        MailIntelligenceError, build_meeting_brief)
        try:
            mailbox, username, password = mailbox_from_environment()
            since = args.since or datetime.now(timezone.utc).strftime("%d-%b-%Y")
            mailbox_client = HostingerReadOnlyMailbox()
            messages = mailbox_client.fetch_recent(
                mailbox, username, password, since=since, limit=args.limit)
            if args.mail_command == "test":
                print("Read-only IMAPS connection successful; {} message(s) fetched.".format(len(messages)))
                print("Oversized messages skipped: {}".format(mailbox_client.last_skipped_oversize))
                print("Messages skipped (size metadata unavailable): {}".format(
                    mailbox_client.last_skipped_size_unavailable))
                print("No message bodies or attachment contents were printed.")
                return 0
            brief = build_meeting_brief(mailbox, messages, query=args.query)
            print("Oversized messages skipped: {}".format(mailbox_client.last_skipped_oversize))
            print("Messages skipped (size metadata unavailable): {}".format(
                mailbox_client.last_skipped_size_unavailable))
            print("Founder-review mail brief: {}".format(args.meeting_title))
            print("Mailbox: {} | messages: {} | attachments: {}".format(
                brief.mailbox, len(brief.messages), brief.attachment_count))
            for item in brief.messages:
                print("- {} | {} | {}".format(item.date or "date unavailable",
                    item.sender or "sender unavailable", item.subject or "(no subject)"))
                for attachment in item.attachments:
                    print("  attachment: {} [{}; {} bytes]".format(
                        attachment.filename, attachment.extraction_status, attachment.size_bytes))
            if brief.resume_candidates:
                print("Possible resume attachments (founder review required):")
                for candidate in brief.resume_candidates:
                    print("- " + candidate)
            for signal in brief.resume_signals:
                print("Resume signals: {}".format(signal.source))
                print("  detected skills: {}".format(", ".join(signal.detected_skills) or "none detected"))
                print("  experience mentions: {}".format("; ".join(signal.experience_mentions) or "none detected"))
            if args.include_excerpts:
                print("Selected message excerpts (untrusted content; founder review required):")
                for highlight in brief.highlights:
                    print("- " + highlight)
            print("Message bodies are not persisted, sent, or passed to a model by this command.")
        except (MailIntelligenceError, ValueError) as exc:
            print(f"Mail operation failed: {exc}", file=sys.stderr); return 2
        return 0
    if args.command == "monitor" and args.monitor_command == "once":
        from .mailbox_monitor import HostingerMailboxMonitor
        monitor = HostingerMailboxMonitor()
        mail_ok = calendar_ok = True
        try:
            mail_result = monitor.scan_until_caught_up(max_scans=5)
            print("Hostinger scan: {} pass(es), {} folder pass(es), {} new message(s), {} meeting candidate(s), backlog={}.".format(
                mail_result.scans, mail_result.folders_scanned, mail_result.messages_scanned,
                mail_result.meeting_candidates, "yes" if mail_result.backlog else "no"))
            if mail_result.backlog:
                print("Mailbox backfill is continuing; run 'quantum-ai mail catch-up' to continue.")
        except Exception as exc:
            mail_ok = False
            print(f"Hostinger mailbox scan failed ({type(exc).__name__}).", file=sys.stderr)
        # Mailbox and Calendar are independent sources. A mailbox outage must not
        # prevent the canonical Google Calendar from refreshing.
        try:
            from .google_oauth import GoogleTokenProvider
            from .google_calendar import GoogleCalendarSync
            provider = GoogleTokenProvider.from_vault()
            identity = provider.verify_identity()
            calendar_result = GoogleCalendarSync(provider.access_token).sync()
            print("Google account verified: {}".format(identity["email"]))
            print("Calendar sync: {} event(s); {} active; {} cancelled; {}.".format(
                calendar_result.events_seen, calendar_result.active_events,
                calendar_result.cancelled_events,
                "full sync" if calendar_result.full_sync else "incremental sync"))
        except Exception as exc:
            calendar_ok = False
            print(f"Google Calendar sync failed ({type(exc).__name__}).", file=sys.stderr)
        print("Discovery only. No invitations were sent and no meeting was joined.")
        return 0 if mail_ok and calendar_ok and not (mail_result.backlog if mail_ok else False) else 2
    if args.command == "dashboard":
        if not os.environ.get("QUANTUM_DASHBOARD_VERIFICATION_KEY", "").strip():
            print(
                "Standalone dashboard startup is disabled: same-UID callers cannot be authenticated. "
                "Launch the native dashboard app instead.",
                file=sys.stderr,
            )
            return 2
        from .dashboard import LocalDashboardServer
        try:
            LocalDashboardServer(port=args.port).serve_forever()
        except KeyboardInterrupt:
            print("\\nQuantum-AI dashboard stopped.")
            return 0
        except Exception as exc:
            print(f"Dashboard failed ({type(exc).__name__}).", file=sys.stderr); return 2
        return 0
    if args.command == "meetings":
        from .meeting_invitations import MeetingRegistry, MeetingInvitationError
        from .meeting_scheduler import MeetingEmailScheduler
        registry = MeetingRegistry()
        if args.meetings_command == "sync":
            scheduler = MeetingEmailScheduler(registry=registry)
            try:
                messages, invitations = scheduler.sync(since=args.since, limit=args.limit)
            except Exception as exc:
                print(f"Meeting email sync failed: {type(exc).__name__}: {exc}", file=sys.stderr); return 2
            print(f"Read-only sync complete: {messages} message(s), {invitations} invitation event(s) processed.")
            print(f"Oversized messages skipped: {scheduler.last_skipped_oversize}")
            print(f"Messages skipped (size metadata unavailable): {scheduler.last_skipped_size_unavailable}")
            print("New or changed events remain pending founder approval; no bot was started.")
            return 0
        if args.meetings_command == "list":
            def display_meeting(item):
                print("{} | {} | {} | {} | {} | {} | {} | {}".format(
                    item.event_key, item.starts_at or "time needs review",
                    item.status, item.approval_state, item.sender or "sender unavailable",
                    item.organizer or "organizer unavailable", item.title or item.meeting_id,
                    item.meeting_url or "Meet URL unavailable"))

            if args.all:
                rows = registry.list()
                if not rows:
                    print("No meeting invitations are registered.")
                    return 0
                print("ALL MEETING RECORDS (including historical and terminal records)")
                for item in rows:
                    display_meeting(item)
                return 0

            from datetime import datetime
            local_now = datetime.now().astimezone()
            upcoming, needs_review, hidden_history = registry.upcoming(now=local_now)
            print("Current local time: {}".format(local_now.isoformat(timespec="minutes")))
            print("\n========== UPCOMING MEETINGS ==========")
            if upcoming:
                for item in upcoming:
                    display_meeting(item)
            else:
                print("No confirmed, timed upcoming meetings were found.")

            if needs_review:
                print("\n========== NEEDS TIME / INVITATION REVIEW ==========")
                for item in needs_review:
                    display_meeting(item)

            if hidden_history:
                print("\nPast, completed, failed or cancelled records hidden: {}".format(hidden_history))
            if not upcoming and not needs_review and not hidden_history:
                print("No meeting invitations are registered.")
            print("\nOnly events with a verified future start time appear under UPCOMING.")
            return 0
        if args.meetings_command == "approve":
            try:
                registry.approve(args.event_key)
            except (KeyError, MeetingInvitationError, ValueError) as exc:
                print(f"Meeting approval failed: {exc}", file=sys.stderr); return 2
            print("Founder approval recorded for this exact meeting event.")
            return 0
        if args.meetings_command == "watch":
            try:
                MeetingEmailScheduler(registry=registry).watch(poll_seconds=args.poll_seconds)
            except KeyboardInterrupt:
                print("\nMeeting watcher stopped by founder.")
                return 0
            except Exception as exc:
                print(f"Meeting watcher stopped safely: {type(exc).__name__}: {exc}", file=sys.stderr); return 2
            return 0

    if args.command == "acceptance" and args.acceptance_command == "preflight":
        import json
        from datetime import datetime, timezone
        from pathlib import Path
        checks = []

        def record(name, status, detail):
            checks.append({"name": name, "status": status, "detail": detail})

        vexa_dir = Path(args.vexa_dir).expanduser()
        try:
            from .vexa_compose_preflight import verify_authenticated_vexa_runtime
            runtime = verify_authenticated_vexa_runtime(vexa_dir)
            record("authenticated_vexa_compose", "PASS",
                   "Pinned Compose services, storage-init and signed Google identity receipt verified.")
            record("google_identity", "PASS",
                   "Approved Google identity receipt verified for " + runtime.identity.email + ".")
        except Exception as exc:
            record("authenticated_vexa_compose", "BLOCKED",
                   "Authenticated Compose/identity preflight failed (" + type(exc).__name__ + ").")
            record("google_identity", "BLOCKED",
                   "No current same-profile Google identity proof was established.")

        try:
            from .vexa_compose_stt_preflight import verify_compose_stt_route
            stt = verify_compose_stt_route(vexa_dir, stt_container=args.stt_container)
            record("whisper_network_configuration", "PASS",
                   "Whisper is attached to configured dedicated STT network " + stt["extra_network"] + ".")
            record("spawned_bot_to_whisper_connectivity", "NOT_PROVEN",
                   "Configuration is present, but a newly spawned bot's live connectivity is not established.")
        except Exception as exc:
            record("whisper_network_configuration", "BLOCKED",
                   "Compose/Whisper network preflight failed (" + type(exc).__name__ + ").")

        try:
            from .macos_audio import MacOSAudioHost
            devices = MacOSAudioHost.list_devices()
            record("macos_audio_devices", "PASS" if devices else "BLOCKED",
                   str(len(devices)) + " audio device(s) enumerated without opening streams.")
        except Exception as exc:
            record("macos_audio_devices", "BLOCKED",
                   "Audio device enumeration failed (" + type(exc).__name__ + ").")

        record("live_google_meet_join", "PENDING",
               "Requires an exact pre-existing meeting, founder delegation, manual host admission, disclosure and participant consent.")
        record("finalized_transcript_and_private_report", "PENDING",
               "Requires a real consented Meet session, finalized transcript, confirmed remote leave and report review.")
        record("mac_audio_loopback_audibility", "PENDING",
               "Requires a second consenting participant to verify Meet audibility, echo, latency, interruption and cancellation.")
        record("automatic_voice_to_person_recognition", "NOT_ALLOWED",
               "Identity must use an authenticated participant resource or explicit founder confirmation; voiceprints are not permitted.")
        record("participant_facing_autonomous_conversation", "BLOCKED",
               "CAPTURE_ONLY remains mandatory; participant-triggered ChatGPT Go inference is not authorized by current plan-use constraints.")
        # Readiness is scoped to the supported CAPTURE_ONLY preflight.
        # Human-meeting gates remain pending; prohibited/unsupported capabilities
        # are reported but are not release prerequisites for capture-only mode.
        required_local = {
            "authenticated_vexa_compose",
            "google_identity",
            "whisper_network_configuration",
            "macos_audio_devices",
        }
        local_checks = {item["name"]: item for item in checks if item["name"] in required_local}
        local_ready = all(
            local_checks.get(name, {}).get("status") == "PASS"
            for name in required_local
        )
        result = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "runtime_mode": "CAPTURE_ONLY",
            "checks": checks,
            "local_preflight_ready": local_ready,
            "release_ready": False,
            "release_status": "PENDING_LIVE_ACCEPTANCE",
            "mutations_performed": [],
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        # Exit 0 means local configuration checks are ready for a founder-led
        # internal acceptance attempt. It never means production/client release.
        return 0 if local_ready else 2

    if args.command == "vexa" and args.vexa_command == "compose-storage-preflight":
        from .vexa_compose_preflight import VexaComposePreflightError, verify_compose_storage_ready
        try:
            status = verify_compose_storage_ready(args.vexa_dir)
        except VexaComposePreflightError as exc:
            print(f"Vexa Compose storage preflight failed: {exc}", file=sys.stderr)
            return 2
        print("Vexa Compose storage preflight: PASS")
        print(f"Vexa revision: {status['revision']}")
        print(f"Userdata prefix: {status['userdata_prefix']}")
        print("Storage-init prefix isolation: PASS")
        print("Read-only check only; no containers, networks or volumes were changed.")
        return 0
    if args.command == "vexa" and args.vexa_command == "compose-stt-preflight":
        from .vexa_compose_stt_preflight import VexaComposeSTTPreflightError, verify_compose_stt_route
        try:
            status = verify_compose_stt_route(args.vexa_dir, stt_container=args.stt_container)
        except VexaComposeSTTPreflightError as exc:
            print(f"Vexa Compose local STT preflight failed: {exc}", file=sys.stderr)
            return 2
        print("Vexa spawned-bot STT network configuration: PASS")
        print(f"Whisper container: {status['container']}")
        print(f"Primary Vexa network: {status['primary_network']}")
        print(f"Additional STT network: {status['extra_network']}")
        print(f"Patched runtime image: {status['runtime_image']}")
        print(f"Whisper endpoint configured: {status['endpoint']}")
        print(f"Runtime-to-Whisper health: {status['runtime_to_whisper_health_status']}")
        print(f"Spawned-bot network configured: {status['spawned_bot_network_configured']}")
        print(f"Actual spawned-bot connectivity: {status['spawned_bot_live_connectivity']}")
        print("Read-only configuration check; no Docker network or container changes were made.")
        return 0
    if args.command == "vexa" and args.vexa_command == "authenticated-preflight":
        from .vexa_compose_preflight import VexaComposePreflightError, verify_authenticated_compose
        try:
            status = verify_authenticated_compose(args.vexa_dir)
            from .vexa_compose_preflight import verify_s3_identity_receipt
            identity = verify_s3_identity_receipt(args.vexa_dir)
        except VexaComposePreflightError as exc:
            print(f"Authenticated Vexa Compose preflight failed: {exc}", file=sys.stderr)
            return 2
        print("Authenticated Vexa Compose configuration: PASS")
        print(f"Vexa revision: {status.revision}")
        print(f"Userdata prefix: {status.userdata_prefix}")
        print("Storage prefix isolation: PASS (storage-init exited successfully)")
        print("Running services: " + ", ".join(status.running_services))
        print("Google browser identity receipt: PASS")
        print(f"Verified Google account: {identity.email}")
        print(f"Profile generation: {identity.profile_generation}")
        print("This does not prove Google Meet admission or a live transcript; those remain founder acceptance gates.")
        return 0
    if args.command == "vexa" and args.vexa_command == "doctor":
        import os
        from .vexa import VexaClient, load_local_vexa_key
        from .vexa_preflight import verify_local_stt
        try:
            stt = verify_local_stt()
            base_url = os.environ.get("QUANTUM_VEXA_BASE_URL", "http://127.0.0.1:18056").strip()
            client = VexaClient(base_url, load_local_vexa_key())
            client.verify_authentication()
        except Exception as exc:
            print(f"Local Vexa readiness failed ({type(exc).__name__}).", file=sys.stderr)
            return 2
        print("Local Vexa API authentication: PASS")
        print("Local STT route: PASS")
        print(f"Vexa endpoint: {base_url}")
        print(f"STT endpoint: {stt.endpoint}")
        print(f"Shared Docker network: {stt.docker_network}")
        print("Synthetic STT smoke and a consented live Meet capture are separate tests.")
        return 0
    if args.command == "vexa" and args.vexa_command == "verify-local-stt":
        from .vexa_preflight import VexaSTTPreflightError, verify_local_stt
        try:
            status = verify_local_stt()
        except VexaSTTPreflightError as exc:
            print(f"Local Vexa STT verification failed: {exc}", file=sys.stderr)
            return 2
        print("Local Vexa -> Whisper route: verified")
        print(f"Vexa container: {status.vexa_container}")
        print(f"STT container: {status.stt_container}")
        print(f"Private Docker network: {status.docker_network}")
        print(f"Effective transcription endpoint: {status.endpoint}")
        print(f"STT health: HTTP {status.health_status}")
        print("This does not prove a live Google Meet bot transcript; run a consented internal meeting test.")
        return 0
    if args.command == "vexa" and args.vexa_command == "configure-key":
        value = getpass.getpass("Self-hosted Vexa Docker API key (hidden): ")
        try: store_local_vexa_key(value)
        except Exception as exc:
            print(f"Vexa key was not saved: {type(exc).__name__}", file=sys.stderr); return 2
        print("Vexa key stored in the OS credential vault.")
        return 0
    return 2

if __name__ == "__main__":
    raise SystemExit(main())
