# Decision Log

| Date | ADR | Decision / status | Rationale and evidence | Impact |
|---|---|---|---|---|
| 2026-12-10 | ADR-0001 | Modular monolith + ports/adapters — ACCEPTED | Empty repo; single-founder prototype; integration uncertainty | Low operational footprint, replaceable adapters |
| 2026-12-10 | ADR-0002 | ChatGPT Go only, official entitlement only — ACCEPTED / BLOCKED EXTERNALLY | No API billing/other models; identity sign-in is not inference entitlement | Reasoning loop blocked until approval and test |
| 2026-12-10 | ADR-0003 | Explicit one-meeting delegation + consent — ACCEPTED | Founder selects one existing meeting; transparency required | No calendar-wide auto-attendance or covert capture |
| 2026-12-10 | ADR-0004 | Versioned source-backed context — ACCEPTED | Chat context is transient; source of truth must be in repo | Every material change updates docs/ADR/status |
| 2026-12-10 | ADR-0005 | ₹0 spend and local-test-only — ACCEPTED | No budget for paid infrastructure | No paid service or auto-charge; uptime limited |
| 2026-12-10 | ADR-0006 | SIWC OSS flow selected, Go plan entitlement unverified — ACCEPTED / BLOCKED | Official OpenAI OSS guide supports local OAuth plan usage, but Go eligibility must be proven | Text-only inference adapter; no audio/video input |
| 2026-12-10 | ADR-0007 | Vexa v0.12.28 capture-only candidate — ACCEPTED | Stable release candidate; local deployment and transcription egress not tested | No speech claims; install gated on resource review |
| 2026-12-10 | ADR-0008 | Client speech triggering inference under founder's SIWC plan — BLOCKED | Third-party-triggered requests require written OpenAI clarification | No client-facing inference until written permission |
| 2026-12-10 | ADR-0009 | Consent-gated in-memory transcript evidence ingestion — ACCEPTED / CI-PASSED (PR #12, run #126) | Vendor-neutral normalized transcript port; no Vexa schema verified | Deduped evidence references, no persistence/model call; withdrawal purges memory |

| 2026-12-10 | ADR-0010 | Vexa REST snapshot bridge — ACCEPTED / CI-PASSED (PR #15, run #132) | Official transcript contract returns completed/draft segments and speaker labels; adapter validates meeting identity, only ingests completed segments, deduplicates snapshots and marks speaker labels unverified | Enables consent-gated transcript-to-evidence bridge; no live Vexa instance validated |
| 2026-12-10 | ADR-0011 | Dependency-free PCM16LE VAD + NLMS AEC primitives — PROPOSED / TEST PENDING | No new dependency or spend; implement testable DSP primitives while requiring actual mic/reference integration before production claims | Acoustic foundation only; no live capture, playback, production AEC or barge-in |

| 2026-12-10 | ADR-0012 | Explicit Vexa meeting supervisor — PROPOSED / CI PENDING | One-shot caller-driven polling, consent recheck per poll, fail-closed cleanup and founder-review report draft | No background scheduler, no hidden reconnect, no live service claim; remote leave failure is surfaced |

| 2026-12-10 | ADR-0013 | Founder presence identity monitor — PROPOSED / CI PENDING | Google Meet participant resources expose signed-in Google user resource IDs; anonymous users only expose display names. Exact ID match plus active latestEndTime=null and consecutive-sample debounce avoids name/voiceprint spoofing | Monitor logic only; Google OAuth, conference lookup, pagination and live polling still required |

| 2026-12-10 | ADR-0014 | Frame-level duplex barge-in controller — IMPLEMENTED / CI PENDING | Compose NLMS AEC, energy VAD and host playback-stop callback in a deterministic PCM16LE frame pipeline | No device capture/output, TTS generation, Google Meet media injection or real-room acoustic validation; host adapter must supply synchronized far-end reference |

| 2026-12-10 | ADR-0015 | Founder-invoked supervisor report export — IMPLEMENTED / CI PENDING | After explicit stop, build evidence-preserving report draft and pass it to existing atomic private DOCX/PDF exporter | No automatic sending/sharing; requires live transcript capture and founder review |

| 2026-12-10 | ADR-0017 | Separate capture-only from conversational inference — ACCEPTED / CI PENDING | Consent-gated transcript capture/reporting does not itself require a reasoning model; client-triggered Go inference remains blocked pending written provider authorization | CAPTURE_ONLY may join and capture only; FULL_DELEGATION/LATE_ARRIVAL_COVER retain the Go authorization gate; no speech or model call in capture-only mode |

| 2026-12-10 | ADR-0018 | Foreground capture-only CLI — ACCEPTED / CI PENDING | Operator attests disclosure, consent and local zero-cost STT; synchronous Vexa polling and founder report export | No inference/speech/automation; manual lobby admission and live STT/Meet validation remain |

| 2026-12-10 | ADR-0020 | Local append-only audit ledger — ACCEPTED | Hash-chained JSONL, file locking, owner-only permissions, fsync and integrity checks | Local tamper detection only; not remote immutable or signed audit storage |
| 2026-12-12 | ADR-0021 (preflight gate) | Verify the local Vexa-to-STT route before capture — IMPLEMENTED / CI-PASSED (run #263; 216 tests) | Founder terminal evidence confirms local Docker network, DNS, health and synthetic STT smoke; automated preflight tests pass for the effective URL, common network, exact DNS target, HTTP health and fail-closed cases | Prevents operator attestation from masking an absent or remote STT route; does not establish live Meet transcription |
| 2026-12-12 | ADR-0022 | Vexa transcript contract and capture confirmation — IMPLEMENTED / CI-PASSED (PR #53; post-merge run #267; 225 tests) | Current Vexa API documents `start`/`end` offsets and optional absolute timestamps; earlier 0.x used `start_time`/`end_time`; bot creation only acknowledges a request | Support current and legacy offsets, prefer aware absolute timestamps, fail closed on conflicting/partial values, require first finalized transcript before reporting, verify local API auth and separate request/transcript audit events |
