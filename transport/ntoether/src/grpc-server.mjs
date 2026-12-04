import grpc from "@grpc/grpc-js";
import protoLoader from "@grpc/proto-loader";
import { timingSafeEqual } from "node:crypto";
import { EventEmitter } from "node:events";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { appendReceipt } from "./ledger.mjs";
import { assertLoopbackAddress, fromGrpc, toGrpc } from "./contract.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const PROTO = path.join(ROOT, "ether.proto");
const LEDGER = process.env.NTOETHER_LEDGER || path.join(ROOT, "events.jsonl");
const ADDRESS = assertLoopbackAddress(process.env.NTOETHER_GRPC_ADDRESS || "127.0.0.1:50051");
const TOKEN = process.env.NTOETHER_TOKEN || "";

if (Buffer.byteLength(TOKEN) < 32) {
  throw new Error("NTOETHER_TOKEN must be configured with at least 32 characters.");
}

function authorized(call) {
  const supplied = call.metadata?.get("x-nexus-token")?.[0];
  if (typeof supplied !== "string") return false;
  const a = Buffer.from(supplied);
  const b = Buffer.from(TOKEN);
  return a.length === b.length && timingSafeEqual(a, b);
}

const definition = protoLoader.loadSync(PROTO, {
  keepCase: true,
  longs: String,
  enums: String,
  defaults: true,
  oneofs: true
});
const proto = grpc.loadPackageDefinition(definition).nexus.ether.v1;
const bus = new EventEmitter();
bus.setMaxListeners(256);
const seen = new Map();
const MAX_SEEN = 10000;

function remember(id) {
  if (seen.has(id)) return false;
  seen.set(id, Date.now());
  if (seen.size > MAX_SEEN) seen.delete(seen.keys().next().value);
  return true;
}

function authError(callback) {
  callback({ code: grpc.status.UNAUTHENTICATED, details: "NtoEther authentication required" });
}

const service = {
  Dispatch(call, callback) {
    if (!authorized(call)) return authError(callback);
    let event;
    try {
      event = fromGrpc(call.request);
    } catch {
      return callback({ code: grpc.status.INVALID_ARGUMENT, details: "Invalid NtoEther event" });
    }
    if (!remember(event.id)) {
      return callback(null, {
        accepted: false,
        event_id: event.id,
        status: "DUPLICATE"
      });
    }
    appendReceipt(LEDGER, event).then(receipt => {
      bus.emit("event", event);
      callback(null, {
        accepted: true,
        event_id: event.id,
        receipt_sha256: receipt.hash,
        status: "ACCEPTED"
      });
    }).catch(() => {
      callback({ code: grpc.status.INTERNAL, details: "Ledger receipt failed" });
    });
  },

  Subscribe(call) {
    if (!authorized(call)) {
      call.destroy(Object.assign(new Error("Unauthenticated"), { code: grpc.status.UNAUTHENTICATED }));
      return;
    }
    const listener = event => {
      if (!call.cancelled) call.write(toGrpc(event));
    };
    bus.on("event", listener);
    const cleanup = () => bus.off("event", listener);
    call.on("cancelled", cleanup);
    call.on("close", cleanup);
  },

  Health(call, callback) {
    if (!authorized(call)) return authError(callback);
    callback(null, {
      status: "READY",
      service: "NtoEther",
      version: "1.0.0"
    });
  }
};

const server = new grpc.Server({
  "grpc.max_receive_message_length": 1024 * 1024,
  "grpc.max_send_message_length": 1024 * 1024
});
server.addService(proto.Ether.service, service);

server.bindAsync(ADDRESS, grpc.ServerCredentials.createInsecure(), (error, port) => {
  if (error) throw error;
  server.start();
  console.log(JSON.stringify({
    component: "ntoether-grpc",
    status: "READY",
    address: ADDRESS,
    bound_port: port
  }));
});

function shutdown() {
  server.tryShutdown(() => process.exit(0));
}
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
