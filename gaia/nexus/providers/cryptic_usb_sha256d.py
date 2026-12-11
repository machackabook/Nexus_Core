"""NEXUS Core mTLS client for the CRYPTIC USB SHA256d LAN gateway.

The client binds to a private IP literal, verifies the server certificate,
presents an enrolled client certificate, and independently recomputes every
returned Bitcoin header hash before exposing the receipt to NEXUS callers.
"""
# fmt: off
from __future__ import annotations
import hashlib
import http.client
import ipaddress
import json
import ssl
import time
from urllib.parse import urlsplit
from typing import Any, Mapping

JOB_SCHEMA = "cryptic.usb-sha256d-job.v1"
RECEIPT_SCHEMA = "cryptic.usb-sha256d-receipt.v1"
MAX_U32 = (1 << 32) - 1
MAX_U256 = (1 << 256) - 1


class MinerTransportError(RuntimeError):
    pass


def _private_endpoint(base_url: str):
    parsed = urlsplit(base_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise MinerTransportError("miner_url_must_be_https_without_userinfo")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise MinerTransportError("miner_url_must_be_origin_only")
    try:
        address = ipaddress.ip_address(parsed.hostname)
    except ValueError as exc:
        raise MinerTransportError("miner_host_must_be_private_ip_literal") from exc
    if not (address.is_private or address.is_loopback) or address.is_unspecified or address.is_multicast:
        raise MinerTransportError("miner_host_must_be_private_or_loopback")
    return parsed.hostname, parsed.port or 443


def _tls_context(ca_file: str, client_cert: str, client_key: str) -> ssl.SSLContext:
    context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=ca_file)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_cert_chain(certfile=client_cert, keyfile=client_key)
    return context


def _target(value: Any, name: str) -> int:
    if not isinstance(value, str) or len(value) != 64:
        raise MinerTransportError(name + "_must_be_32_byte_hex")
    try:
        result = int(value, 16)
    except ValueError as exc:
        raise MinerTransportError(name + "_hex_invalid") from exc
    if not 0 < result <= MAX_U256:
        raise MinerTransportError(name + "_out_of_range")
    return result


def validate_job(job: Mapping[str, Any]) -> dict[str, Any]:
    fields = {"schema","job_id","network_id","adapter_id","header_prefix_hex","share_target_hex","network_target_hex","nonce_start","nonce_end_exclusive","expires_at"}
    if not isinstance(job, Mapping) or set(job) != fields:
        raise MinerTransportError("job_fields_mismatch")
    if job["schema"] != JOB_SCHEMA:
        raise MinerTransportError("job_schema_unsupported")
    for key in ("job_id","network_id","adapter_id"):
        if not isinstance(job[key], str) or not job[key] or len(job[key].encode("utf-8")) > 256:
            raise MinerTransportError(key + "_invalid")
    prefix = job["header_prefix_hex"]
    if not isinstance(prefix, str) or len(prefix) != 152:
        raise MinerTransportError("header_prefix_must_be_76_bytes")
    try:
        if len(bytes.fromhex(prefix)) != 76:
            raise MinerTransportError("header_prefix_must_be_76_bytes")
    except ValueError as exc:
        raise MinerTransportError("header_prefix_hex_invalid") from exc
    start, end = job["nonce_start"], job["nonce_end_exclusive"]
    if any(isinstance(x, bool) or not isinstance(x, int) for x in (start,end)) or not 0 <= start < end <= (1 << 32):
        raise MinerTransportError("nonce_range_invalid")
    expiry = job["expires_at"]
    if isinstance(expiry, bool) or not isinstance(expiry, int) or expiry <= int(time.time()):
        raise MinerTransportError("job_expired_or_expiry_invalid")
    share = _target(job["share_target_hex"], "share_target")
    network = _target(job["network_target_hex"], "network_target")
    if network > share:
        raise MinerTransportError("network_target_must_be_at_least_as_difficult_as_share_target")
    return dict(job)


def verify_receipt(receipt: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(receipt, Mapping) or receipt.get("schema") != RECEIPT_SCHEMA:
        raise MinerTransportError("receipt_schema_invalid")
    try:
        header = bytes.fromhex(receipt["header_hex"])
    except (KeyError, TypeError, ValueError) as exc:
        raise MinerTransportError("receipt_header_invalid") from exc
    if len(header) != 80:
        raise MinerTransportError("receipt_header_must_be_80_bytes")
    nonce = receipt.get("nonce")
    start, end = receipt.get("nonce_start"), receipt.get("nonce_end_exclusive")
    if any(isinstance(x, bool) or not isinstance(x, int) for x in (nonce,start,end)):
        raise MinerTransportError("receipt_nonce_window_invalid")
    if not 0 <= start < end <= (1 << 32) or not start <= nonce < end:
        raise MinerTransportError("receipt_nonce_outside_assigned_window")
    if header[76:80] != nonce.to_bytes(4, "little"):
        raise MinerTransportError("receipt_header_nonce_mismatch")
    digest = hashlib.sha256(hashlib.sha256(header).digest()).digest()
    display_hash = digest[::-1].hex()
    pow_value = int.from_bytes(digest, "little")
    share = _target(receipt.get("share_target_hex"), "share_target")
    network = _target(receipt.get("network_target_hex"), "network_target")
    if network > share:
        raise MinerTransportError("receipt_target_order_invalid")
    share_met, network_met = pow_value <= share, pow_value <= network
    status = "NETWORK_TARGET_CANDIDATE" if network_met else "WORK_VERIFIED" if share_met else "WORK_REJECTED"
    if receipt.get("block_hash_display_order") != display_hash:
        raise MinerTransportError("receipt_block_hash_mismatch")
    if receipt.get("pow_value_hex") != f"{pow_value:064x}":
        raise MinerTransportError("receipt_pow_value_mismatch")
    if receipt.get("status") != status:
        raise MinerTransportError("receipt_status_mismatch")
    if receipt.get("pool_submission") != "NOT_ATTEMPTED":
        raise MinerTransportError("pool_evidence_requires_separate_NCBRE_event")
    if receipt.get("network_acceptance") != "NOT_ESTABLISHED":
        raise MinerTransportError("network_acceptance_requires_full_node_evidence")
    if receipt.get("chain_confirmation") != "NOT_ESTABLISHED":
        raise MinerTransportError("chain_confirmation_requires_full_node_evidence")
    return {
        "valid": True,
        "status": status,
        "block_hash_display_order": display_hash,
        "pow_value_hex": f"{pow_value:064x}",
        "share_target_met": share_met,
        "network_target_met": network_met,
    }


class CrypticUsbSha256dClient:
    def __init__(self, *, base_url: str, ca_file: str, client_cert: str,
                 client_key: str, timeout: float = 15.0):
        self.host, self.port = _private_endpoint(base_url)
        self.context = _tls_context(ca_file, client_cert, client_key)
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
        conn = http.client.HTTPSConnection(self.host, self.port, context=self.context, timeout=self.timeout)
        body = json.dumps(dict(payload), separators=(",", ":"), ensure_ascii=False).encode("utf-8") if payload is not None else None
        headers = {"Accept":"application/json", "Cache-Control":"no-store"}
        if body is not None:
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(len(body))
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            raw = response.read(65537)
            if len(raw) > 65536:
                raise MinerTransportError("miner_response_too_large")
            if response.status < 200 or response.status >= 300:
                raise MinerTransportError("miner_http_" + str(response.status))
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise MinerTransportError("miner_response_not_object")
            return value
        except ssl.SSLError as exc:
            raise MinerTransportError("miner_tls_verification_failed") from exc
        except (OSError, http.client.HTTPException) as exc:
            raise MinerTransportError("miner_transport_failed") from exc
        except json.JSONDecodeError as exc:
            raise MinerTransportError("miner_response_invalid_json") from exc
        finally:
            conn.close()

    def health(self) -> dict[str, Any]:
        result = self._request("GET", "/v1/health")
        if result.get("service") != "CRYPTIC-USB-SHA256D" or result.get("ledger_integrity") is not True:
            raise MinerTransportError("miner_health_or_ledger_check_failed")
        return result

    def devices(self) -> list[dict[str, Any]]:
        result = self._request("GET", "/v1/devices")
        rows = result.get("devices")
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise MinerTransportError("miner_device_inventory_invalid")
        return rows

    def submit(self, job: Mapping[str, Any]) -> dict[str, Any]:
        checked = validate_job(job)
        receipt = self._request("POST", "/v1/jobs", checked)
        proof = verify_receipt(receipt)
        return {"receipt":receipt,"independent_verification":proof}
