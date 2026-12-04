import { createHash } from "node:crypto";
import { appendFile, mkdir, readFile } from "node:fs/promises";
import path from "node:path";

let queue = Promise.resolve();
const ZERO_HASH = "0".repeat(64);

function sha256(value) {
  return createHash("sha256").update(value, "utf8").digest("hex");
}

async function lastHash(file) {
  try {
    const raw = await readFile(file, "utf8");
    const last = raw.trimEnd().split("\n").at(-1);
    if (!last) return ZERO_HASH;
    const record = JSON.parse(last);
    return typeof record.hash === "string" ? record.hash : ZERO_HASH;
  } catch (error) {
    if (error.code === "ENOENT") return ZERO_HASH;
    throw error;
  }
}

// Payloads are deliberately not written to the ledger. Only their digest and size
// are retained, avoiding accidental persistence of raw chat, secrets, or private data.
export function appendReceipt(file, event) {
  const operation = queue.then(async () => {
    await mkdir(path.dirname(file), { recursive: true });
    const payload = JSON.stringify(event.payload ?? {});
    const previous_hash = await lastHash(file);
    const body = {
      recorded_at: new Date().toISOString(),
      protocol: event.protocol,
      event_id: event.id,
      event_type: event.type,
      source: event.source,
      target: event.target,
      correlation_id: event.correlation_id,
      ttl: event.ttl,
      payload_bytes: Buffer.byteLength(payload, "utf8"),
      payload_sha256: sha256(payload),
      previous_hash
    };
    const hash = sha256(JSON.stringify(body));
    const receipt = { ...body, hash };
    await appendFile(file, JSON.stringify(receipt) + "\n", { encoding: "utf8", mode: 0o600 });
    return receipt;
  });
  queue = operation.catch(() => {});
  return operation;
}
