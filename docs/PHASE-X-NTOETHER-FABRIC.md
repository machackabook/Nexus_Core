# PHASE X — NtoEther Transport Fabric

**Status:** Additive implementation proposal; CI and runtime evidence required before production promotion.  
**Mode:** AUDIT-FIRST / GATED-EVOLUTION  
**Version:** 1.0.0

## Existing substrate preserved

This integration adds a Node.js 22 transport package alongside the existing Python GAIA runtime. It does not replace the current gateway, Drive federation, notebook, provider, or CI workflows.

The corresponding Cloudflare source lives in the Azazeleous/CRYPTIC project and extends the existing `gaia-genesis-device-relay` Durable Object contract. Existing `/device` and `/mcp` paths remain supported.

## Data path

`local gRPC ⇄ NtoEther agent ⇄ authenticated WSS /device ⇄ GaiaRelay Durable Object ⇄ peer agents`

The local gRPC service uses Protocol Buffers and binds to loopback only. The WSS connection is outbound. The existing MCP request/response envelope remains supported on the same socket.

## Integrity and safety

- Event IDs are deduplicated at the relay and local gRPC service.
- TTL is bounded and decremented at each relay hop.
- Correlation IDs and source/target identities travel with each event.
- Local append-only receipts use a SHA-256 hash chain.
- Ledger entries retain payload hashes and sizes, not raw payloads.
- Authentication uses Worker secret `DEVICE_TOKEN`; live Cloudflare inventory currently shows no secret bindings, so provision it before connecting. No token is committed or copied into GitHub.
- gRPC is insecure only on loopback; do not expose port 50051.
- Cross-repository GitHub dispatch is optional and requires `NEXUS_MESH_TOKEN` in each sender repository.

## Project mesh

- `machackabook/Nexus_Core`: local transport implementation, tests, sender and receipt workflow.
- `Azazeleous/CRYPTIC`: Cloudflare Durable Object relay implementation, relay tests, existing sender extended to target Nexus Core, and receipt workflow.
- `NexusCryptic/NEXUS_Protocol`: existing receipt workflow extended to admit the two approved source repositories.

Every receiver validates protocol, source allowlist, commit SHA, workflow URL, timestamp, and SHA-256. Receipt workflows are read-only and publish artifacts; they do not modify source repositories.

## Promotion gates

1. GitHub Actions contract tests pass in all affected pull requests.
2. Cloudflare content-only update is reviewed and preserves existing Worker metadata, bindings, and secrets.
3. Cloudflare deployment/version is read back and verified.
4. At least two authenticated devices connect and exchange a bounded event.
5. gRPC health, duplicate suppression, TTL behavior, and ledger hash-chain are verified.
6. GAIA Memory Bridge receives a private verification receipt.
7. ADAM proof gates review the evidence before production promotion.

A CI pass does not prove a live device connection. A Cloudflare upload does not prove multi-node propagation. A ledger hash proves integrity of recorded bytes, not the truth of event claims.
