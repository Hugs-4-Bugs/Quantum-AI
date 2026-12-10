# Vexa transcript bridge

Status: implemented and unit-tested against the documented Vexa REST transcript shape; live service not yet verified.

## Contract
- Fetches `GET /transcripts/{platform}/{native_meeting_id}` through the existing loopback-only Vexa client.
- Requires response platform and native meeting ID to match the delegated meeting.
- Accepts only `segments[]` entries with `completed: true`; drafts are ignored and can later be replaced by a completed segment.
- Uses Vexa relative `start_time` / `end_time` offsets anchored to an explicit timezone-aware meeting start. It does not guess the timezone of Vexa's potentially-naive absolute timestamps.
- Deduplicates stable completed segments across repeated REST snapshots.
- Maps Vexa speaker display labels as **unverified**. Diarization is not identity verification and may be absent or wrong.
- Requires active consent at every poll and at ingestion. The caller must stop the bridge and remote bot when consent is withdrawn.
- `stop()` can stop the remote bot; no automatic polling thread or scheduler is started.

## Known limitations
This adapter handles transcript text, not raw audio. Vexa's speaker attribution is text-level diarization, not isolated audio tracks or biometric identity. Acoustic VAD, echo cancellation, TTS, and live speech injection are separate systems and are not implemented here. A live test requires an available Vexa service, a valid local key, and a founder-controlled meeting with participant consent.


## Local endpoint credential safety
The local Vexa HTTP client rejects non-loopback endpoints, URL user-info/query/fragment/path prefixes, and all HTTP redirects so its API key cannot be forwarded to a redirect destination. Response bodies are capped at 4 MB. Use only a trusted local Vexa process; loopback binding alone does not authenticate the service.
