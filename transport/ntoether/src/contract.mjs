import { randomUUID } from "node:crypto";

export const PROTOCOL = "ntoether/1";
export const MAX_EVENT_BYTES = 256 * 1024;
const TYPE = /^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$/;

export function validateEvent(event) {
  if (!event || typeof event !== "object" || Array.isArray(event)) return false;
  if (event.protocol !== PROTOCOL) return false;
  if (typeof event.id !== "string" || event.id.length < 8 || event.id.length > 128) return false;
  if (typeof event.type !== "string" || !TYPE.test(event.type)) return false;
  if (typeof event.source !== "string" || !TYPE.test(event.source)) return false;
  if (typeof event.target !== "string" || !(event.target === "*" || TYPE.test(event.target))) return false;
  if (typeof event.timestamp !== "string" || !Number.isFinite(Date.parse(event.timestamp))) return false;
  if (typeof event.correlation_id !== "string" || !TYPE.test(event.correlation_id)) return false;
  if (!Number.isInteger(event.ttl) || event.ttl < 0 || event.ttl > 16) return false;
  if (event.payload !== undefined && (event.payload === null || typeof event.payload !== "object" || Array.isArray(event.payload))) return false;
  try {
    if (Buffer.byteLength(JSON.stringify(event), "utf8") > MAX_EVENT_BYTES) return false;
  } catch {
    return false;
  }
  return true;
}

export function createEvent(type, payload, source, options = {}) {
  const event = {
    protocol: PROTOCOL,
    id: randomUUID(),
    type,
    source,
    target: options.target || "*",
    timestamp: new Date().toISOString(),
    correlation_id: options.correlationId || randomUUID(),
    ttl: options.ttl ?? 8,
    payload: payload ?? {}
  };
  if (!validateEvent(event)) throw new TypeError("Invalid NtoEther event");
  return event;
}

export function toGrpc(event) {
  if (!validateEvent(event)) throw new TypeError("Invalid NtoEther event");
  return {
    id: event.id,
    protocol: event.protocol,
    type: event.type,
    source: event.source,
    target: event.target,
    timestamp: event.timestamp,
    correlation_id: event.correlation_id,
    ttl: event.ttl,
    payload_json: JSON.stringify(event.payload ?? {})
  };
}

export function fromGrpc(message) {
  let payload = {};
  try {
    payload = JSON.parse(message.payload_json || "{}");
  } catch {
    throw new TypeError("Invalid gRPC payload_json");
  }
  const event = {
    protocol: message.protocol,
    id: message.id,
    type: message.type,
    source: message.source,
    target: message.target || "*",
    timestamp: message.timestamp,
    correlation_id: message.correlation_id || "",
    ttl: Number(message.ttl),
    payload
  };
  if (!validateEvent(event)) throw new TypeError("Invalid gRPC NtoEther event");
  return event;
}
