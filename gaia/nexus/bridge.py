# fmt: off\n#!/usr/bin/env python3
import argparse
import json
import os
from datetime import datetime

from gaia.nexus.providers.colab_gemini import invoke as invoke_colab_gemini
from gaia.nexus.providers.cryptic_usb_sha256d import CrypticUsbSha256dClient


class NexusBridge:
    def __init__(self):
        self.gaia_root = os.environ.get("GAIA_ROOT", os.path.expanduser("~/NEXUS_CORE"))
        self.log_file = os.path.join(self.gaia_root, "logs", "bridge_status.log")
        self.colab_host = os.environ.get("NEXUS_COLAB_HOST", "colab")

    def log(self, message):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{timestamp}] {message}"
        print(entry)
        try:
            os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
            with open(self.log_file, "a") as f:
                f.write(entry + "\n")
        except Exception:
            pass

    def execute_handshake(self):
        self.log("Executing Gaia.Nexus mesh handshake...")
        state = {
            "node_status": "ONLINE",
            "gaia_root": self.gaia_root,
            "handshake": "SUCCESS",
            "providers": {
                "gemini": {
                    "backend": os.environ.get("NEXUS_GEMINI_BACKEND", "direct"),
                    "colab_host": self.colab_host,
                    "colab_transport": "ssh-stdin"
                }
            },
            "timestamp": datetime.now().isoformat()
        }
        self.log(f"State Reconciliation: {json.dumps(state)}")
        return state

    def usb_client(self):
        required = ("NEXUS_USB_MINER_URL", "NEXUS_USB_MINER_CA", "NEXUS_USB_MINER_CERT", "NEXUS_USB_MINER_KEY")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise RuntimeError("Missing local USB miner settings: " + ", ".join(missing))
        return CrypticUsbSha256dClient(
            base_url=os.environ["NEXUS_USB_MINER_URL"],
            ca_file=os.environ["NEXUS_USB_MINER_CA"],
            client_cert=os.environ["NEXUS_USB_MINER_CERT"],
            client_key=os.environ["NEXUS_USB_MINER_KEY"],
        )

    def usb_health(self):
        return self.usb_client().health()

    def usb_devices(self):
        return self.usb_client().devices()

    def usb_submit(self, job):
        result = self.usb_client().submit(job)
        receipt = result["receipt"]
        import hashlib
        receipt_sha256 = hashlib.sha256(json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        self.log(
            "USB SHA256d receipt "
            f"id={receipt.get('receipt_id')} job={receipt.get('job_id')} "
            f"status={receipt.get('status')} receipt_sha256={receipt_sha256}"
        )
        return result

    def gemini(self, prompt):
        receipt = invoke_colab_gemini(prompt, host=self.colab_host)
        self.log(
            "Gemini Colab receipt "
            f"sha256={receipt.stdout_sha256} duration_ms={receipt.duration_ms} exit={receipt.exit_code}"
        )
        return receipt


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("handshake")
    gemini = sub.add_parser("gemini")
    gemini.add_argument("prompt", nargs="*")
    gemini.add_argument("--receipt", action="store_true")
    sub.add_parser("usb-health")
    sub.add_parser("usb-devices")
    usb_submit = sub.add_parser("usb-submit")
    usb_submit.add_argument("--job-file", default=None)

    args = parser.parse_args()
    bridge = NexusBridge()

    if args.command == "gemini":
        import sys
        prompt = " ".join(args.prompt).strip() if args.prompt else sys.stdin.read().strip()
        receipt = bridge.gemini(prompt)
        if args.receipt:
            from dataclasses import asdict
            print(json.dumps(asdict(receipt), ensure_ascii=False))
        else:
            print(receipt.text)
        return

    if args.command == "usb-health":
        print(json.dumps(bridge.usb_health(), ensure_ascii=False, sort_keys=True))
        return

    if args.command == "usb-devices":
        print(json.dumps(bridge.usb_devices(), ensure_ascii=False, sort_keys=True))
        return

    if args.command == "usb-submit":
        import sys
        raw = open(args.job_file, "r", encoding="utf-8").read() if args.job_file else sys.stdin.read()
        job = json.loads(raw)
        print(json.dumps(bridge.usb_submit(job), ensure_ascii=False, sort_keys=True))
        return

    bridge.execute_handshake()


if __name__ == "__main__":
    main()
