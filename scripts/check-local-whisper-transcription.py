#!/usr/bin/env python3
"""Probe a loopback Whisper OpenAI-compatible transcription endpoint with synthetic speech."""
from __future__ import annotations

import argparse
import getpass
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_ENDPOINT = "http://127.0.0.1:8083"
TEST_PHRASE = "Quantum AI local transcription endpoint test."
MAX_RESPONSE = 2_000_000


def validate_endpoint(value: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except ValueError:
        raise ValueError("Endpoint URL is malformed.") from None
    if (
        parsed.scheme != "http" or not parsed.hostname or parsed.username
        or parsed.password or parsed.query or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise ValueError("Only an HTTP loopback endpoint without credentials/path is allowed.")
    host = parsed.hostname.casefold()
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = host == "localhost"
    if not loopback:
        raise ValueError("Refusing to send test audio to a non-loopback endpoint.")
    if port is None or not 1 <= port <= 65535:
        raise ValueError("An explicit valid loopback port is required.")
    return f"http://{host}:{port}"


def make_test_wav(directory: Path) -> bytes:
    say = shutil.which("say")
    afconvert = shutil.which("afconvert")
    if not say or not afconvert:
        raise RuntimeError("macOS say and afconvert are required to generate local synthetic speech.")
    text_file = directory / "test-phrase.txt"
    aiff_file = directory / "test-phrase.aiff"
    wav_file = directory / "test-phrase.wav"
    text_file.write_text(TEST_PHRASE, encoding="utf-8")
    text_file.chmod(0o600)
    subprocess.run(
        [say, "-f", str(text_file), "-o", str(aiff_file)],
        check=True, capture_output=True, timeout=30,
    )
    subprocess.run(
        [afconvert, "-f", "WAVE", "-d", "LEI16@16000", "-c", "1",
         str(aiff_file), str(wav_file)],
        check=True, capture_output=True, timeout=30,
    )
    payload = wav_file.read_bytes()
    if len(payload) < 1000 or len(payload) > 5_000_000:
        raise RuntimeError("Generated synthetic WAV has an unexpected size.")
    return payload


def post_transcription(endpoint: str, audio: bytes, token: str | None) -> dict:
    boundary = "----QuantumAI" + secrets.token_hex(16)
    parts = [
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="model"\r\n\r\n'
            "whisper-1\r\n"
        ).encode(),
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="response_format"\r\n\r\n'
            "verbose_json\r\n"
        ).encode(),
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="temperature"\r\n\r\n'
            "0\r\n"
        ).encode(),
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="quantum-ai-local-probe.wav"\r\n'
            "Content-Type: audio/wav\r\n\r\n"
        ).encode() + audio + b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ]
    request = urllib.request.Request(
        endpoint + "/v1/audio/transcriptions",
        data=b"".join(parts),
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
            **({"X-API-Key": token, "Authorization": "Bearer " + token} if token else {}),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=75) as response:
            raw = response.read(MAX_RESPONSE + 1)
            status = response.status
    except urllib.error.HTTPError as exc:
        exc.close()
        raise RuntimeError(f"Local transcription endpoint rejected the probe (HTTP {exc.code}).") from None
    except Exception as exc:
        raise RuntimeError(f"Could not reach local transcription endpoint ({type(exc).__name__}).") from None
    if status < 200 or status >= 300 or len(raw) > MAX_RESPONSE:
        raise RuntimeError("Local transcription endpoint returned an invalid response.")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Local transcription endpoint did not return JSON.") from None
    if not isinstance(value, dict):
        raise RuntimeError("Local transcription response must be a JSON object.")
    text = value.get("text")
    segments = value.get("segments")
    if not isinstance(text, str) or not text.strip():
        if not (isinstance(segments, list) and any(
            isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"].strip()
            for item in segments
        )):
            raise RuntimeError("Endpoint responded but returned no non-empty transcription.")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--prompt-token", action="store_true",
                        help="Prompt securely for a local endpoint API token.")
    args = parser.parse_args()
    try:
        endpoint = validate_endpoint(args.endpoint)
        token = os.environ.get("QUANTUM_LOCAL_WHISPER_API_TOKEN")
        if args.prompt_token:
            token = getpass.getpass("Local Whisper API token (hidden): ")
        with tempfile.TemporaryDirectory(prefix="quantum-ai-whisper-probe-") as tmp:
            audio = make_test_wav(Path(tmp))
            print("Sending only a locally generated synthetic speech phrase to " + endpoint)
            result = post_transcription(endpoint, audio, token or None)
        segments = result.get("segments")
        count = len(segments) if isinstance(segments, list) else 1
        print("PASS: POST /v1/audio/transcriptions accepted synthetic WAV and returned text.")
        print(f"Transcript segment count: {count}")
        print("The synthetic transcript itself was not printed or persisted.")
        print("No microphone, meeting audio, remote endpoint, or Vexa bot was used.")
        return 0
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print("FAIL: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
