import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, symlink, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import {
  assertLoopbackAddress,
  createEvent,
  fromGrpc,
  toGrpc,
  validateEvent
} from "../transport/ntoether/src/contract.mjs";
import {
  appendReceipt,
  verifyReceiptLedger
} from "../transport/ntoether/src/ledger.mjs";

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

test("gRPC listener accepts loopback IPs and rejects public or wildcard binds", () => {
  assert.equal(assertLoopbackAddress("127.0.0.1:50051"), "127.0.0.1:50051");
  assert.equal(assertLoopbackAddress("[::1]:50051"), "[::1]:50051");
  assert.throws(() => assertLoopbackAddress("0.0.0.0:50051"), /loopback/);
  assert.throws(() => assertLoopbackAddress("192.168.1.20:50051"), /loopback/);
  assert.throws(() => assertLoopbackAddress("localhost:50051"), /loopback/);
  assert.throws(() => assertLoopbackAddress("127.0.0.1:0"), /port/);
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
    assert.equal(await verifyReceiptLedger(file), receipt.hash);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("refuses to append after receipt-chain tampering", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "ntoether-tamper-"));
  const file = path.join(dir, "ledger.jsonl");
  try {
    await appendReceipt(file, createEvent("gaia.probe", { sequence: 1 }, "GAIA-TERMUX"));
    const records = (await readFile(file, "utf8")).trim().split("\n").map(line => JSON.parse(line));
    records[0].payload_bytes += 1;
    await writeFile(file, records.map(record => JSON.stringify(record)).join("\n") + "\n");
    await assert.rejects(verifyReceiptLedger(file), /record-hash mismatch/);
    await assert.rejects(
      appendReceipt(file, createEvent("gaia.probe", { sequence: 2 }, "GAIA-TERMUX")),
      /record-hash mismatch/
    );
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("refuses a symlinked receipt ledger path", async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), "ntoether-symlink-"));
  const target = path.join(dir, "target.jsonl");
  const file = path.join(dir, "ledger.jsonl");
  try {
    await writeFile(target, "");
    await symlink(target, file);
    await assert.rejects(
      appendReceipt(file, createEvent("gaia.probe", {}, "GAIA-TERMUX"))
    );
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
