# ADR-0006: Official SIWC OSS Plan Usage

- Status: Accepted design; Go eligibility blocked pending account test
- Date: 2026-12-10

## Context
Founder requires ChatGPT Go as the only reasoning engine. OpenAI documents an open-source/local Sign in with ChatGPT dynamic-client flow for eligible Responses API usage.

## Decision
Implement only documented OSS OAuth/PKCE with a user-controlled local runtime, explicit plan-use scope, local secure token storage, and Responses requests with store=false and stream=true. Never use API keys, cookies, private endpoints, proxies or another model.

Go eligibility remains unverified because the Help Center and OSS developer quickstart do not make the same plan-specific claim. Test with the founder's actual account. If not eligible, stop.

SIWC preview does not accept audio/video input or transcription API; meeting audio needs a separate consented media/transcription adapter, and only text segments may be sent to reasoning.

## Consequences
Local OAuth client and secure storage are required. Express consent is required for background use. ChatGPT conversation history/memories are not exposed. Inference failures stop; no fallback.
