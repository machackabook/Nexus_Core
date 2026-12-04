import { constants } from "node:fs";
import { createHash } from "node:crypto";
import { mkdir, open, readFile } from "node:fs/promises";
import path from "node:path";

let queue = Promise.resolve();
const ZERO_HASH = "0".repeat(64);

function sha256(value) {
  return createHash("sha256").update(value, "utf8").digest("hex");
}

export async function verifyReceiptLedger(file) {
  let raw;
  try {
    raw = await readFile(file, "utf8");
  } catch (error) {
    if (error.code === "ENOENT") return ZERO_HASH;
    throw error;
  }

  const lines = raw.split(/\r?\n/);
  if (lines.at(-1) === "") lines.pop();
  let previous = ZERO_HASH;
  for (let index = 0; index < lines.length; index++) {
    const line = lines[index];
    if (!line) throw new Error("Receipt ledger contains an empty record at line " + (index + 1));
    let record;
    try {
      record = JSON.parse(line);
    } catch {
      throw new Error("Receipt ledger contains malformed JSON at line " + (index + 1));
    }
    if (!record || typeof record !== "object" || typeof record.hash !== "string") {
      throw new Error("Receipt ledger record is missing its hash at line " + (index + 1));
    }
    const { hash, ...body } = record;
    if (body.previous_hash !== previous) {
      throw new Error("Receipt ledger previous-hash mismatch at line " + (index + 1));
    }
    if (sha256(JSON.stringify(body)) !== hash) {
      throw new Error("Receipt ledger record-hash mismatch at line " + (index + 1));
    }
    previous = hash;
  }
  return previous;
}

// Payloads are deliberately not written to the ledger. Only their digest and size
// are retained, avoiding accidental persistence of raw chat, secrets, or private data.
export function appendReceipt(file, event) {
  const operation = queue.then(async () => {
    await mkdir(path.dirname(file), { recursive: true });
    const payload = JSON.stringify(event.payload ?? {});
    const previous_hash = await verifyReceiptLedger(file);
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
    const noFollow = constants.O_NOFOLLOW ?? 0;
    const handle = await open(
      file,
      constants.O_WRONLY | constants.O_APPEND | constants.O_CREAT | noFollow,
      0o600
    );
    try {
      await handle.chmod(0o600);
      await handle.writeFile(JSON.stringify(receipt) + "\n", "utf8");
      await handle.sync();
    } finally {
      await handle.close();
    }
    return receipt;
  });
  queue = operation.catch(() => {});
  return operation;
}
