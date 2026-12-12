# Vexa transcript bridge

Status: implemented and unit-tested against current and legacy Vexa REST transcript timestamps; live service not yet verified.

## Contract
- Fetches `GET /transcripts/{platform}/{native_meeting_id}` through the existing loopback-only Vexa client.
- Requires response platform and native meeting ID to match the delegated meeting.
- Accepts only `segments[]` entries with `completed: true`; drafts are ignored and can later be replaced by a completed segment.
- Uses Vexa `absolute_start_time` / `absolute_end_time` when both are supplied and timezone-aware. Otherwise it uses current `start` / `end` relative offsets and accepts legacy `start_time` / `end_time` aliases. When both offset schemas are present, conflicting values are rejected. Relative offsets are anchored to the explicit timezone-aware meeting start; naive absolute timestamps are never guessed.
- Deduplicates stable completed segments across repeated REST snapshots.
- Maps Vexa speaker display labels as **unverified**. Diarization is not identity verification and may be absent or wrong.
- Requires active consent at every poll and at ingestion. The caller must stop the bridge and remote bot when consent is withdrawn.
- `stop()` can stop the remote bot; no automatic polling thread or scheduler is started.
- A successful `POST /bots` is recorded as a join request, not confirmed admission. The first accepted finalized transcript is separately recorded as evidence that the bot was admitted and transcription is flowing.
- The foreground capture command requires at least one finalized segment within a bounded startup timeout (default 120 seconds). It stops the bot and refuses to export an empty report when no segment arrives.

The current Vexa Meetings API documents segment fields `start`, `end`, `completed`, `speaker` and `confidence`; some responses also carry `absolute_start_time` / `absolute_end_time` for wall-clock timing. Older 0.x responses used `start_time` / `end_time`. The adapter prefers complete absolute timestamps, supports both relative offset spellings, and preserves strict meeting-identity, consent and segment validation.

## Known limitations
This adapter handles transcript text, not raw audio. Vexa's speaker attribution is text-level diarization, not isolated audio tracks or biometric identity. Acoustic VAD, echo cancellation, TTS, and live speech injection are separate systems and are not implemented here. A live test requires an available Vexa service, a valid local key, and a founder-controlled meeting with participant consent.


## Local endpoint credential safety
The local Vexa HTTP client rejects non-loopback endpoints, URL user-info/query/fragment/path prefixes, and all HTTP redirects so its API key cannot be forwarded to a redirect destination. Response bodies are capped at 4 MB. Use only a trusted local Vexa process; loopback binding alone does not authenticate the service.
