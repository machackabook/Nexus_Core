#!/usr/bin/env python3
# [SS][TDOC-HIVE-SYNERGY-V9-COGNITION-MESH]
# Copyright: The Architect / Nexus / Cryptic News LLC
# Project: The Nexus Generation: GaiaSSoul | Series: The Nexus of Gaia
"""Hive Synergy V9: bounded, local-first cognition and task execution.

No shell execution or arbitrary task payloads. Only fixed read-only actions can
be promoted automatically. The JSONL ledger is tamper-evident, not immutable.
AES-256-GCM envelopes require out-of-band key distribution and explicit peers.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import platform
import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any

PROTOCOL = "nexus-hive-mesh/9"
READ_ONLY_ACTIONS = frozenset({"health_snapshot", "tool_inventory"})
SAFE_TOOLS = ("git", "python3", "node", "gh", "openssl", "jq", "nmap", "tmux", "ffmpeg", "termux-api")
_LOCK = RLock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".hive-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


class HashChainLedger:
    """Append-only event log with a verifiable SHA-256 predecessor chain."""
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def verify(self) -> dict[str, Any]:
        previous = "0" * 64
        count = 0
        if not self.path.exists():
            return {"valid": True, "records": 0, "head": previous}
        with self.path.open("rb") as stream:
            for line_number, raw in enumerate(stream, 1):
                if not raw.strip():
                    continue
                try:
                    record = json.loads(raw)
                except Exception as exc:
                    return {"valid": False, "line": line_number, "reason": "invalid_json", "detail": str(exc)}
                claimed = record.pop("record_hash", None)
                if record.get("previous_hash") != previous:
                    return {"valid": False, "line": line_number, "reason": "previous_hash_mismatch"}
                actual = sha256(canonical(record))
                if claimed != actual:
                    return {"valid": False, "line": line_number, "reason": "record_hash_mismatch"}
                previous = actual
                count += 1
        return {"valid": True, "records": count, "head": previous}

    def append(self, node_id: str, event: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        with _LOCK:
            check = self.verify()
            if not check["valid"]:
                raise RuntimeError(f"ledger integrity failure: {check}")
            record = {
                "timestamp": utc_now(), "node_id": node_id, "event": event,
                "data": data or {}, "previous_hash": check["head"],
            }
            record["record_hash"] = sha256(canonical(record))
            with self.path.open("ab") as stream:
                stream.write(canonical(record) + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            return record


class Raven:
    """Capture host facts; never executes work."""
    @staticmethod
    def capture(node_id: str) -> dict[str, Any]:
        load = None
        try:
            load = list(os.getloadavg())
        except (AttributeError, OSError):
            pass
        memory = {}
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                key, _, rest = line.partition(":")
                if key in ("MemTotal", "MemAvailable"):
                    memory[key] = rest.strip()
        except OSError:
            pass
        version = ""
        try:
            version = Path("/proc/version").read_text(errors="ignore").lower()
        except OSError:
            pass
        environment = "termux" if Path("/data/data/com.termux").exists() else (
            "crostini" if "chromeos" in version else "linux"
        )
        return {
            "observed_at": utc_now(), "node_id": node_id, "environment": environment,
            "os": platform.platform(), "python": platform.python_version(),
            "cpu_count": os.cpu_count(), "load_average": load, "memory": memory,
        }


class Eyte:
    """Interpret observations into bounded signals, not commands."""
    @staticmethod
    def analyze(observation: dict[str, Any]) -> dict[str, Any]:
        load = observation.get("load_average") or []
        load1 = load[0] if load else None
        cores = max(1, int(observation.get("cpu_count") or 1))
        normalized = (load1 / cores) if isinstance(load1, (int, float)) else None
        high = normalized is not None and normalized >= 1.5
        return {
            "load_per_core": round(normalized, 3) if normalized is not None else None,
            "pressure": "high" if high else "normal",
            "signal": "resource_pressure" if high else "baseline",
        }


class Adam:
    """ADAM gates: Observe -> Propose -> Validate -> Promote."""
    @staticmethod
    def validate(task: dict[str, Any]) -> tuple[bool, str]:
        required = {"schema", "task_id", "action", "payload", "risk", "status"}
        if not required.issubset(task):
            return False, "missing_required_fields"
        if task.get("schema") != PROTOCOL:
            return False, "unsupported_schema"
        try:
            uuid.UUID(str(task.get("task_id", "")))
        except (ValueError, TypeError, AttributeError):
            return False, "invalid_task_id"
        if task.get("action") not in READ_ONLY_ACTIONS:
            return False, "action_not_allowlisted"
        if task.get("risk") != "low":
            return False, "risk_not_low"
        if task.get("payload") != {}:
            return False, "payload_must_be_empty"
        forbidden = {"command", "shell", "script", "executable", "args", "path"}
        if forbidden.intersection(task):
            return False, "executable_fields_forbidden"
        if task.get("status") != "PROPOSED":
            return False, "invalid_initial_state"
        return True, "validated"

    @staticmethod
    def promote(task: dict[str, Any]) -> dict[str, Any]:
        valid, reason = Adam.validate(task)
        if not valid:
            raise ValueError(f"ADAM validation rejected task: {reason}")
        promoted = dict(task)
        promoted["status"] = "PROMOTED"
        promoted["promotion"] = "automatic_read_only_allowlist"
        promoted["promoted_at"] = utc_now()
        return promoted


class HiveSynergyV9:
    def __init__(self, root: str | Path | None = None):
        default = Path(os.environ.get("NEXUS_HIVE_HOME", Path.home() / ".nexus" / "hive"))
        self.root = Path(root or default).expanduser()
        self.state, self.tasks, self.results = (self.root / name for name in ("state", "tasks", "results"))
        self.ledger = HashChainLedger(self.root / "ledger" / "events.jsonl")
        for directory in (self.state, self.tasks, self.results):
            directory.mkdir(parents=True, exist_ok=True)
        self.node_id = self._node_identity()

    def _node_identity(self) -> str:
        path = self.state / "node_id"
        if path.exists():
            value = path.read_text().strip()
            if value:
                return value
        value = str(uuid.uuid4())
        path.write_text(value + "\n")
        try:
            path.chmod(0o600)
        except OSError:
            pass
        return value

    def observe(self) -> tuple[dict[str, Any], dict[str, Any]]:
        observation = Raven.capture(self.node_id)
        interpretation = Eyte.analyze(observation)
        self.ledger.append(self.node_id, "OBSERVE", {
            "observation_sha256": sha256(canonical(observation)), "interpretation": interpretation
        })
        return observation, interpretation

    def _model_actions(self, observation: dict[str, Any], interpretation: dict[str, Any]) -> list[str] | None:
        if os.environ.get("NEXUS_HIVE_COGNITION_PROVIDER") != "gemini-colab":
            return None
        try:
            from gaia.nexus.providers.colab_gemini import invoke
            prompt = json.dumps({
                "task": "Select safe diagnostic actions for a local node.",
                "allowed_actions": sorted(READ_ONLY_ACTIONS),
                "observation": {
                    "environment": observation.get("environment"),
                    "cpu_count": observation.get("cpu_count"),
                    "load_average": observation.get("load_average"),
                    "interpretation": interpretation,
                },
                "rules": [
                    "Return JSON only in the form {\"actions\":[...]}.",
                    "Select only from allowed_actions.",
                    "Do not propose shell commands, network scans, installs, repository writes, or financial actions.",
                    "If no action is needed, return an empty actions array.",
                ],
            }, sort_keys=True)
            receipt = invoke(prompt, host=os.environ.get("NEXUS_COLAB_HOST"), timeout=90)
            proposal = json.loads(receipt.text)
            actions = proposal.get("actions", []) if isinstance(proposal, dict) else []
            if not isinstance(actions, list):
                raise ValueError("model_actions_must_be_list")
            accepted = []
            for action in actions:
                if isinstance(action, str) and action in READ_ONLY_ACTIONS and action not in accepted:
                    accepted.append(action)
            self.ledger.append(self.node_id, "MODEL_PROPOSAL", {
                "provider": receipt.provider, "model": receipt.model,
                "stdout_sha256": receipt.stdout_sha256, "accepted_actions": accepted,
            })
            return accepted
        except Exception as exc:
            # Preserve operation: reject malformed/unavailable model output and use
            # the deterministic baseline. Never log prompts, credentials, or raw output.
            self.ledger.append(self.node_id, "MODEL_PROPOSAL_REJECTED", {
                "reason": type(exc).__name__, "fallback": "deterministic",
            })
            return None

    def propose(self, observation: dict[str, Any], interpretation: dict[str, Any]) -> list[dict[str, Any]]:
        # Model suggestions are advisory. ADAM validates every candidate again.
        actions = self._model_actions(observation, interpretation)
        if actions is None:
            actions = ["health_snapshot"] if interpretation["pressure"] == "high" else [
                "health_snapshot", "tool_inventory"
            ]
        proposed = []
        for action in actions:
            task = {
                "schema": PROTOCOL, "task_id": str(uuid.uuid4()), "created_at": utc_now(),
                "source_node": self.node_id, "action": action, "payload": {},
                "risk": "low", "status": "PROPOSED",
                "observation_sha256": sha256(canonical(observation)),
            }
            valid, reason = Adam.validate(task)
            self.ledger.append(self.node_id, "PROPOSE", {
                "task_id": task["task_id"], "action": action, "validation": reason
            })
            if valid:
                proposed.append(task)
        return proposed

    def _run_action(self, action: str) -> dict[str, Any]:
        if action == "health_snapshot":
            return Raven.capture(self.node_id)
        if action == "tool_inventory":
            return {"available_tools": {name: shutil.which(name) is not None for name in SAFE_TOOLS}}
        raise ValueError("action_not_allowlisted")

    def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        promoted = Adam.promote(task)
        result = {
            "task_id": promoted["task_id"], "node_id": self.node_id,
            "action": promoted["action"], "completed_at": utc_now(),
            "output": self._run_action(promoted["action"]),
        }
        result["result_sha256"] = sha256(canonical(result))
        atomic_json(self.results / f'{promoted["task_id"]}.json', result)
        self.ledger.append(self.node_id, "EXECUTE_READ_ONLY", {
            "task_id": promoted["task_id"], "action": promoted["action"],
            "result_sha256": result["result_sha256"],
        })
        return result

    def cycle(self, execute_read_only: bool = False) -> dict[str, Any]:
        observation, interpretation = self.observe()
        proposals = self.propose(observation, interpretation)
        for task in proposals:
            atomic_json(self.tasks / f'{task["task_id"]}.json', task)
        results = [self.execute(task) for task in proposals] if execute_read_only else []
        return {
            "protocol": PROTOCOL, "node_id": self.node_id, "interpretation": interpretation,
            "proposed": proposals, "executed": results, "ledger": self.ledger.verify(),
        }

    @staticmethod
    def _key() -> bytes:
        encoded = os.environ.get("NEXUS_HIVE_MESH_KEY_B64", "")
        if not encoded:
            raise RuntimeError("NEXUS_HIVE_MESH_KEY_B64 is required for mesh encryption")
        try:
            key = base64.b64decode(encoded, validate=True)
        except Exception as exc:
            raise RuntimeError("mesh key must be valid base64") from exc
        if len(key) != 32:
            raise RuntimeError("mesh key must decode to exactly 32 bytes")
        return key

    def seal(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError as exc:
            raise RuntimeError("install cryptography to use AES-256-GCM mesh envelopes") from exc
        nonce = os.urandom(12)
        aad = f"{PROTOCOL}:{self.node_id}".encode()
        ciphertext = AESGCM(self._key()).encrypt(nonce, canonical(payload), aad)
        return {
            "protocol": PROTOCOL, "sender": self.node_id, "algorithm": "AES-256-GCM",
            "nonce_b64": base64.b64encode(nonce).decode(),
            "ciphertext_b64": base64.b64encode(ciphertext).decode(),
        }

    def open_envelope(self, envelope: dict[str, Any]) -> dict[str, Any]:
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError as exc:
            raise RuntimeError("install cryptography to open AES-256-GCM mesh envelopes") from exc
        if envelope.get("protocol") != PROTOCOL or envelope.get("algorithm") != "AES-256-GCM":
            raise ValueError("unsupported_mesh_envelope")
        sender = envelope.get("sender")
        trusted = {item.strip() for item in os.environ.get("NEXUS_HIVE_TRUSTED_NODES", "").split(",") if item.strip()}
        if not sender or sender not in trusted:
            raise PermissionError("sender_not_explicitly_trusted; set NEXUS_HIVE_TRUSTED_NODES")
        nonce = base64.b64decode(envelope["nonce_b64"], validate=True)
        ciphertext = base64.b64decode(envelope["ciphertext_b64"], validate=True)
        if len(nonce) != 12:
            raise ValueError("invalid_nonce")
        aad = f"{PROTOCOL}:{sender}".encode()
        plaintext = AESGCM(self._key()).decrypt(nonce, ciphertext, aad)
        value = json.loads(plaintext)
        if not isinstance(value, dict):
            raise ValueError("mesh_payload_must_be_object")
        return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hive Synergy V9 bounded cognition mesh")
    parser.add_argument("--root", help="state root (default: ~/.nexus/hive)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    cycle = sub.add_parser("cycle")
    cycle.add_argument("--execute-read-only", action="store_true")
    sub.add_parser("verify-ledger")
    seal = sub.add_parser("seal")
    seal.add_argument("input")
    seal.add_argument("output")
    open_cmd = sub.add_parser("open")
    open_cmd.add_argument("input")
    open_cmd.add_argument("output")
    args = parser.parse_args(argv)
    hive = HiveSynergyV9(args.root)
    if args.command == "status":
        print(json.dumps({"node_id": hive.node_id, "root": str(hive.root), "ledger": hive.ledger.verify()}, indent=2))
    elif args.command == "verify-ledger":
        check = hive.ledger.verify()
        print(json.dumps(check, indent=2))
        return 0 if check["valid"] else 2
    elif args.command == "cycle":
        print(json.dumps(hive.cycle(args.execute_read_only), indent=2))
    elif args.command == "seal":
        payload = json.loads(Path(args.input).read_text())
        atomic_json(Path(args.output), hive.seal(payload))
    elif args.command == "open":
        envelope = json.loads(Path(args.input).read_text())
        atomic_json(Path(args.output), hive.open_envelope(envelope))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
