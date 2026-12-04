import grpc from "@grpc/grpc-js";
import protoLoader from "@grpc/proto-loader";
import WebSocket from "ws";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { fromGrpc, toGrpc, validateEvent } from "./contract.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const PROTO = path.join(ROOT, "ether.proto");
const TOKEN = process.env.NTOETHER_TOKEN || "";
const WS_URL = process.env.NTOETHER_WS_URL || "";
const NODE_ID = process.env.NTOETHER_NODE_ID || "GAIA-TERMUX";
const GRPC_ADDRESS = process.env.NTOETHER_GRPC_ADDRESS || "127.0.0.1:50051";
const MCP_URL = process.env.NTOETHER_MCP_URL || "http://127.0.0.1:8787/mcp";
const MAX_BODY = 1024 * 1024;

if (Buffer.byteLength(TOKEN) < 32) throw new Error("NTOETHER_TOKEN is missing or too short.");
if (!WS_URL.startsWith("wss://")) throw new Error("NTOETHER_WS_URL must use wss://.");
if (!/^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$/.test(NODE_ID)) throw new Error("Invalid NTOETHER_NODE_ID.");

const definition = protoLoader.loadSync(PROTO, {
  keepCase: true,
  longs: String,
  defaults: true,
  oneofs: true
});
const proto = grpc.loadPackageDefinition(definition).nexus.ether.v1;
const client = new proto.Ether(GRPC_ADDRESS, grpc.credentials.createInsecure());

function metadata() {
  const value = new grpc.Metadata();
  value.set("x-nexus-token", TOKEN);
  return value;
}

let socket;
let subscription;
let stopped = false;
let retry = 1000;
const inbound = new Set();

function send(frame) {
  if (socket?.readyState !== WebSocket.OPEN) return false;
  socket.send(JSON.stringify(frame));
  return true;
}

function dispatchInbound(event) {
  if (!validateEvent(event)) return;
  if (inbound.has(event.id)) return;
  inbound.add(event.id);
  client.Dispatch(toGrpc(event), metadata(), (error, result) => {
    if (error || !result?.accepted) inbound.delete(event.id);
    if (error) console.error("[NtoEther:gRPC]", error.message);
  });
}

function subscribeLocalBus() {
  subscription?.cancel();
  subscription = client.Subscribe({ subscriber_id: NODE_ID }, metadata());

  subscription.on("data", message => {
    let event;
    try {
      event = fromGrpc(message);
    } catch (error) {
      console.error("[NtoEther] Invalid local gRPC event:", error.message);
      return;
    }
    if (inbound.has(event.id)) {
      inbound.delete(event.id);
      return;
    }
    if (event.ttl <= 0) return;
    send({ type: "ether.event", event });
  });

  subscription.on("error", error => {
    if (!stopped) console.error("[NtoEther:subscription]", error.message);
  });
}

async function proxyMcpRequest(frame) {
  const body = typeof frame.body === "string" ? frame.body : "";
  if (!body || Buffer.byteLength(body, "utf8") > MAX_BODY) {
    send({ type: "response", id: frame.id, status: 413, headers: {}, body: "" });
    return;
  }

  try {
    const headers = {};
    for (const name of ["content-type", "accept", "mcp-protocol-version", "mcp-session-id"]) {
      const value = frame.headers?.[name];
      if (typeof value === "string") headers[name] = value;
    }
    const response = await fetch(MCP_URL, {
      method: "POST",
      headers,
      body,
      signal: AbortSignal.timeout(120000)
    });
    const bytes = Buffer.from(await response.arrayBuffer());
    if (bytes.length > MAX_BODY) {
      send({ type: "response", id: frame.id, status: 502, headers: {}, body: "" });
      return;
    }
    const responseHeaders = {};
    for (const name of ["content-type", "mcp-session-id", "mcp-protocol-version"]) {
      const value = response.headers.get(name);
      if (value) responseHeaders[name] = value;
    }
    send({
      type: "response",
      id: frame.id,
      status: response.status,
      headers: responseHeaders,
      body: bytes.toString("utf8")
    });
  } catch (error) {
    send({
      type: "response",
      id: frame.id,
      status: 502,
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ error: "local_mcp_gateway_unavailable", detail: String(error.message).slice(0, 160) })
    });
  }
}

function connect() {
  if (stopped) return;
  socket = new WebSocket(WS_URL, {
    headers: {
      Authorization: `Bearer ${TOKEN}`,
      "X-Nexus-Node": NODE_ID
    },
    maxPayload: MAX_BODY
  });

  socket.on("open", () => {
    retry = 1000;
    console.log(`[NtoEther] WSS connected: ${NODE_ID}`);
    subscribeLocalBus();
    send({
      type: "ether.event",
      event: {
        protocol: "ntoether/1",
        id: `online-${NODE_ID}-${Date.now()}`,
        type: "node.online",
        source: NODE_ID,
        target: "*",
        timestamp: new Date().toISOString(),
        correlation_id: NODE_ID,
        ttl: 8,
        payload: { transport: "wss+grpc", version: "1.0.0" }
      }
    });
  });

  socket.on("message", raw => {
    let frame;
    try { frame = JSON.parse(raw.toString()); }
    catch { return; }

    if (frame.type === "request" && typeof frame.id === "string") {
      void proxyMcpRequest(frame);
      return;
    }
    if (frame.type === "ether.event") {
      dispatchInbound(frame.event);
      return;
    }
    if (frame.type === "ether.receipt") {
      console.log("[NtoEther:receipt]", frame.status || "received", frame.event_id || "");
    }
  });

  socket.on("error", error => console.error("[NtoEther:WSS]", error.message));
  socket.on("close", () => {
    subscription?.cancel();
    subscription = undefined;
    if (stopped) return;
    setTimeout(connect, retry);
    retry = Math.min(retry * 2, 30000);
  });
}

function shutdown() {
  stopped = true;
  subscription?.cancel();
  socket?.close();
  client.close();
  console.log("[NtoEther] shutdown requested");
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
connect();
