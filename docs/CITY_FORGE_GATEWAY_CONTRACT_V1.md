# Nexus_Core — GAIA City Forge Gateway Contract v1

**State:** PROPOSED / contract-only  
**Provider path:** Nexus AI Gateway → Colab SSH backend → Gemini  
**Factory path:** Golden Atlas Forge CitizenForge  
**Identity path:** CRYPTIC Identity Fabric  
**Promotion path:** ADAM Observe → Propose → Validate → Promote

## 1. Current gateway finding

The current gateway in gaia/nexus/gateway.py binds to 127.0.0.1 by default and exposes /health plus /v1/gemini/generate and /api/gemini. It has a request-size limit but no authentication middleware, no origin allowlist, and no per-client rate limiter. It returns backend exception text in a response detail field.

Therefore the current gateway is not yet an authenticated public agent-control plane. Do not expose it to a LAN, tailnet, public network, or browser origin as a privileged city endpoint until the security prerequisites below are implemented and tested.

The existing Gemini credential remains on the Colab backend side. It must never be copied into the city page, GitHub Pages, browser storage, public manifests, or client logs.

## 2. Proposed request path

1. City UI submits a bounded citizen-generation request to Nexus_Core.
2. Authentication middleware verifies a local operator session and explicit capability.
3. Policy layer validates request size, blueprint ID, allowed role, objective length, and generation budget.
4. Gemini produces a structured blueprint proposal only; model output is untrusted data.
5. Golden Atlas Forge validates the blueprint schema, computes a canonical digest, and materializes a PROPOSED CitizenRecord.
6. CRYPTIC may bind an application identity only through an existing approved identity process. No credential issuance or mutation is part of this flow.
7. The local enclave provisioner creates private storage outside the web root.
8. ADAM requires independent evidence and human approval before ACTIVE promotion.

## 3. Proposed API contract

### POST /v1/city/citizens/propose

Request fields:
- request_id: caller-generated opaque correlation ID.
- blueprint_id: optional known blueprint identifier.
- role: bounded role label.
- district: bounded city district label.
- objective: plain-text goal, maximum 240 characters.
- required_skills: array of at most 16 short labels.
- policy_version: required policy identifier.

Response fields:
- request_id
- citizen_id
- blueprint_id
- blueprint_sha256
- lifecycle_state = PROPOSED
- evidence_state = PROPOSED
- cognition_mode = PROVIDER_PENDING
- enclave_state = NOT_PROVISIONED
- source_provider and model identifiers
- redacted execution receipt

The endpoint must not accept arbitrary shell commands, Python source, file paths, arbitrary URLs, raw tool calls, secrets, private key material, or direct provider credentials.

### POST /v1/city/events/append

Accepts a bounded, schema-validated event envelope. It must require an authenticated actor and a trusted server-side signer. Browser-generated hashes are not signed receipts. Append-only behavior must be implemented by the approved ledger service, not by client claims.

## 4. Required security controls before implementation

- Authentication and capability-based authorization for every city endpoint.
- Strict origin allowlist and CSRF protection for browser sessions.
- Loopback-only default bind; explicit reviewed network exposure configuration.
- Request and response size caps, per-session rate limits, and bounded generation budgets.
- JSON schema validation before and after model inference.
- Treat model output as untrusted data; no dynamic eval, shell, import, file write, or tool execution.
- Redact secrets and private memory from prompts, logs, traces, and receipts.
- Do not return raw backend stderr or exception details to untrusted clients.
- Server-side provider credentials only; never send them to the browser.
- Signed ledger receipts and independent ADAM verification.
- Explicit operator approval before any state promotion.

## 5. Failure semantics

- 400: invalid schema or unsupported fields.
- 401: missing/invalid local session.
- 403: capability or policy denial.
- 413: payload or output exceeds size limit.
- 429: generation budget or rate limit exhausted.
- 502: provider unavailable; return a stable error code, not raw backend details.
- 503: ledger signer or enclave service unavailable.

Failures must not create partial active citizens. A failed proposal remains absent or is recorded as a redacted failed attempt according to the approved ledger policy.

## 6. Integration ownership

- Golden Atlas Forge owns blueprint validation and CitizenRecord materialization.
- Nexus_Core owns authenticated provider routing and bounded API transport.
- CRYPTIC owns identity binding and cryptographic attestation policy.
- Enclave provisioning owns private storage and recovery evidence.
- ADAM owns evidence gates and promotion decisions.
- NEXUS City owns visualization and user interaction; it does not hold provider secrets or identity authority.

## 7. Current status

This document is a proposed interface contract only. No city endpoint, authentication middleware, browser-to-Gemini request, remote citizen execution, or signed city event service is implemented by this change. The current Gemini gateway remains local-only by default and must be hardened before the city can invoke it.
