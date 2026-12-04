import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { createEvent, fromGrpc, toGrpc, validateEvent } from "../transport/ntoether/src/contract.mjs";
import { appendReceipt } from "../transport/ntoether/src/ledger.mjs";

test("creates and validates a canonical NtoEther event", () => {
  const event = createEvent("gaia.probe", { ok: true }, "GAIA-TERMUX");
  assert.equal(event.protocol, "ntoether/1");
  assert.equal(validateEvent(event), true);
});

test("rejects unsupported protocol, malformed TTL, and oversized payloads", () => {
  const event = createEvent("gaia.probe", {}, "GAIA-TERMUX");
  assert.equal(validateEvent({ ...event, protocol: "other/1" }), false);
  assert.equal(validateEvent({ ...event, ttl: 17 }), false);
  assert.equal(validateEvent({ ...event, ttl: -1 }), false);
  assert.equal(validateEvent({ ...event, payload: { value: "x".repeat(270000) } }), false);
});

test("round-trips events through the Protocol Buffer field contract", () => {
  const event = createEvent("gaia.probe", { sequence: 7 }, "GAIA-TERMUX");
  assert.deepEqual(fromGrpc(toGrpc(event)), event);
});

test("writes a hash-chained receipt without storing the raw payload", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "ntoether-"));
  const file = path.join(dir, "ledger.jsonl");
  try {
    const event = createEvent("gaia.private", { secretLike: "must-not-be-written" }, "GAIA-TERMUX");
    const receipt = await appendReceipt(file, event);
    const raw = await readFile(file, "utf8");
    assert.match(receipt.hash, /^[a-f0-9]{64}$/);
    assert.match(receipt.payload_sha256, /^[a-f0-9]{64}$/);
    assert.equal(raw.includes("must-not-be-written"), false);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
