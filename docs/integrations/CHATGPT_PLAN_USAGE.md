# ChatGPT Plan Usage Integration — Official SIWC OSS Flow

Last reviewed: 2026-12-10. OAuth client implementation is experimental; not proof of account eligibility or permission for autonomous client-meeting use.

## Supported flow
OpenAI documents Sign in with ChatGPT for open-source/local apps. The app registers a user-defined agent, uses a stable opaque host ID, requests PKCE authorization, receives an issued dynamic client ID, validates the ID token and granted scopes, then sends eligible text requests to the public Responses API using the OAuth access token.

Official references:
- https://developers.openai.com/siwc/quickstart
- https://developers.openai.com/siwc/token-sharing-open-source
- https://developers.openai.com/siwc/token-sharing-open-source/sign-in
- https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference
- https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations
- https://openai.com/policies/sign-in-with-chatgpt-terms/

## OAuth requirements
- Local loopback callback on 127.0.0.1 using the exact URI for authorization and token exchange.
- First registration uses client_id=dynamic_agent_client; persist the issued oaiapp client ID, never the dynamic placeholder.
- Use stable opaque ext_agent_host_id and agent_name_hint=Quantum-AI.
- Scopes: openid profile email offline_access resource.invoke chatgpt.tokens.use.direct.
- Resource: https://api.openai.com/v1.
- Generate fresh state, nonce and PKCE S256 verifier per attempt.
- Exchange authorization code at the documented token endpoint; no client secret or API key for this OSS dynamic-registration flow.
- Validate ID-token signature against OpenAI JWKS, issuer, audience, expiry, nonce and subject.
- Verify granted scopes include chatgpt.tokens.use.direct. Identity-only authorization never enables inference.
- Store credentials only in protected local user-controlled storage. Never commit or log tokens.
- Responses requests must use store=false and stream=true; accept inference only after response.completed.

## Critical Go-plan eligibility uncertainty
The OpenAI Help Center describes Go, Plus and Pro plan usage in participating commercial apps. The open-source developer quickstart currently names Plus and Pro in its user-facing eligibility example, while the OSS guide says plan usage is available to open-source partners. It does not clearly establish Go eligibility for this exact OSS flow.
- Do not claim Go is eligible until the founder authorizes this app and a real request succeeds.
- If OAuth omits chatgpt.tokens.use.direct, or inference returns subscription_sharing_user_not_eligible, mark BLOCKED.
- Do not buy credits, configure an API key, use another model, or loop OAuth retries.
- App usage limits must be user-controlled in ChatGPT Settings > Usage. Do not enable post-limit credits without explicit founder choice.

## SIWC capability limitations
The current OSS plan-usage preview supports text, images and files only when accepted by the selected model. It does not support audio/video input, transcription API, Files upload API, hosted file search, hosted MCP, Code Interpreter, native computer use or tool search on this flow. Do not send raw meeting audio to this Responses path. A separate consented transcription pipeline must provide text segments. Speech generation/output is a separate unproven component.

## Terms and user control
SIWC terms require requests to originate from the user's local runtime or a remote runtime only that user controls, and require express consent before background use. Quantum-AI must run under the founder's control with explicit per-meeting delegation. It cannot provide general-purpose model API access to other users or route third-party requests through the founder's plan.

## Failure handling
- 401: validate account, identity and scopes.
- 403: stop and surface permission/region/policy restriction.
- 429 subscription_sharing_usage_limit_exceeded: pause plan inference; never silently switch model/billing.
- 503 subscription_sharing_usage_unavailable: bounded retry only.
- subscription_sharing_user_not_eligible: mark blocked; do not retry-loop.
- Stream must terminate with response.completed; failed/incomplete/aborted streams are not successful.

## Implementation status
DESIGN DOCUMENTED. OAuth client, local secure credential storage, Go-account authorization and live inference test are NOT IMPLEMENTED / NOT VERIFIED.
