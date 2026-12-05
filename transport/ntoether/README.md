# NtoEther transport fabric

NtoEther is the event contract shared by the GAIA WebSocket relay and the local gRPC service.

## Topology

- Cloudflare Durable Object: authenticated WebSocket relay.
- Device agent: outbound WSS connection to the existing \`/device\` endpoint.
- gRPC: Protocol Buffers service on loopback only, default \`127.0.0.1:50051\`.
- MCP: the existing local Streamable HTTP gateway, default \`http://127.0.0.1:8787/mcp\`.
- Ledger: append-only JSONL receipts; payload bodies are not stored, only their SHA-256 and byte count.

## Runtime

Node.js 22 or newer is required.

\`\`\`sh
cd transport/ntoether
npm install --no-audit --no-fund
cp .env.example .env
# Set NTOETHER_TOKEN locally to the provisioned Cloudflare DEVICE_TOKEN.
# Set NTOETHER_WS_URL to the deployed Worker URL plus /device.
set -a; . ./.env; set +a
npm run check
npm test
\`\`\`

Start the local service and device agent in separate Termux sessions:

\`\`\`sh
npm run server
npm run agent
\`\`\`

The gRPC listener enforces numeric loopback addresses (\`127.0.0.1\` or \`[::1]\`) and rejects wildcard, LAN, and public binds. The device opens an outbound WSS connection; no inbound mobile port is exposed.

## Event contract

Every event carries \`protocol\`, \`id\`, \`type\`, \`source\`, \`target\`, \`timestamp\`, \`correlation_id\`, \`ttl\`, and \`payload\`. TTL is bounded to 0–16. Relay forwarding decrements TTL and deduplicates event IDs. Receipts do not contain raw payloads.

## Ledger behavior

Before every append, the ledger verifies every existing record's canonical hash and previous-hash link. A malformed, truncated, tampered, or symlinked ledger path is rejected rather than extended. Appends use restrictive file permissions and fsync the file handle. This is tamper-evident local storage, not external WORM storage or a guarantee of physical power-loss durability. One writer process per ledger path is supported.

## Security and integration boundaries

- \`NTOETHER_TOKEN\` must match the Cloudflare Worker secret \`DEVICE_TOKEN\`. The live Cloudflare inventory currently reports no secret bindings, so provision this secret before connecting; the secret value is never read from Cloudflare or committed.
- Provision \`CHATGPT_TOKEN\` separately before using the Worker's \`/mcp\` endpoint.
- gRPC uses authenticated metadata and an insecure channel only because the listener is enforced to numeric loopback. Do not tunnel or bind it to a public interface.
- The relay forwards MCP request frames and NtoEther event frames over the same authenticated device socket.
- GitHub cross-repository dispatch requires a repository secret named \`NEXUS_MESH_TOKEN\` with \`contents:write\` on the approved receiver repositories. If absent, the mesh workflow skips dispatch and reports that boundary.
- The current shared \`NTOETHER_TOKEN\` is a transport bearer credential, not distinct per-device cryptographic identity. Do not treat the node label as hardware attestation or proof of device ownership.
- CI validates source and contract code; it does not prove a live device connection or production deployment.
