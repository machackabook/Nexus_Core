# NEXUS Core ↔ CRYPTIC USB SHA256d Provider v1

Status: source adapter proposal; requires an enrolled USB host and reviewed ASIC driver.

Nexus_Core is the actual device-facing bridge repository in this connected account. Its existing Gaia/Nexus bridge currently handles Gemini-over-SSH and the local AI gateway. The new provider adds a separate, explicitly invoked mTLS client for the CRYPTIC USB SHA256d gateway.

## Provider contract

- Private IP literal only; no public WAN endpoint or DNS-rebinding ambiguity.
- TLS server verification against a configured CA file.
- Mutual TLS client certificate and private key from local files; never committed.
- GET /v1/health and /v1/devices require the client certificate.
- POST /v1/jobs accepts only the versioned NCBRE job envelope.
- NEXUS independently recomputes the exact 80-byte header SHA256d and verifies nonce window, block hash, PoW integer, share target, and network target before returning the receipt.
- Pool submission, network acceptance and chain confirmation remain separate evidence events.

## CLI integration

The bridge exposes usb-health, usb-devices and usb-submit commands. usb-submit requires a job JSON file or standard input; it never mines without an explicit job submission. The provider writes only a compact receipt digest/status to the existing NEXUS bridge log.

## Required local environment

NEXUS_USB_MINER_URL=https://192.168.x.y:9443
NEXUS_USB_MINER_CA=/path/to/lan-ca.pem
NEXUS_USB_MINER_CERT=/path/to/nexus-client.pem
NEXUS_USB_MINER_KEY=/path/to/nexus-client.key

Use the actual RFC1918 address assigned to the USB host. Do not copy private keys into the repository or cloud logs. The gateway's certificate CN must be explicitly authorized by its client allowlist and scoped to the adapter IDs it may submit.

## Ownership boundary

NEXUS Core routes jobs and independently checks the returned proof. CRYPTIC owns the hardware-specific USB driver and local receipt journal. NCBRE owns Bitcoin template, pool and full-node evidence. ADAM decides whether evidence may be promoted. Golden Atlas adds a second independent recomputation and immutable source-level event. Unity is display-only.
