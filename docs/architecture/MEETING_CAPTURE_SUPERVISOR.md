# Meeting capture supervisor

Status: deterministic orchestration implemented; live Vexa/Meet session not tested.

The supervisor connects the existing meeting lifecycle, consented evidence pipeline, Vexa join/transcript/leave client and founder-review report draft builder.

- Join is permitted only after MeetingRuntime is ACTIVE with GRANTED consent and capture enabled.
- The caller explicitly invokes poll_once; no hidden thread, timer, background process or calendar watcher is created.
- Consent and runtime state are checked before every poll.
- Any polling or join error stops the remote bot, disables runtime capture and purges the in-memory evidence buffer (fail closed).
- Normal stop leaves the consented in-memory evidence available for a founder-only draft; consent withdrawal purges it.
- Report draft creation is allowed only after capture has stopped.
- This module does not implement lobby admission, raw audio, speech, inference, browser control or reconnect. The host must own lifecycle retries and show explicit status to the founder.
