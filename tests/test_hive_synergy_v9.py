import json
import tempfile
import unittest
from pathlib import Path

from gaia.nexus.hive_synergy_v9 import Adam, HashChainLedger, HiveSynergyV9, PROTOCOL


class HiveSynergyV9Tests(unittest.TestCase):
    def test_hash_chain_round_trip_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = HashChainLedger(Path(directory) / "events.jsonl")
            ledger.append("node-a", "OBSERVE", {"value": 1})
            ledger.append("node-a", "PROPOSE", {"value": 2})
            self.assertTrue(ledger.verify()["valid"])
            rows = ledger.path.read_text().splitlines()
            record = json.loads(rows[0])
            record["data"]["value"] = 999
            rows[0] = json.dumps(record)
            ledger.path.write_text("\n".join(rows) + "\n")
            self.assertFalse(ledger.verify()["valid"])

    def test_adam_rejects_unapproved_actions_and_command_fields(self):
        base = {
            "schema": PROTOCOL, "task_id": "task-1", "action": "health_snapshot",
            "payload": {}, "risk": "low", "status": "PROPOSED"
        }
        self.assertTrue(Adam.validate(base)[0])
        self.assertFalse(Adam.validate({**base, "action": "shell"})[0])
        self.assertFalse(Adam.validate({**base, "command": "rm -rf /"})[0])
        self.assertFalse(Adam.validate({**base, "payload": {"path": "/etc"}})[0])
        self.assertFalse(Adam.validate({**base, "task_id": "../../escape"})[0])

    def test_cycle_generates_only_bounded_proposals(self):
        with tempfile.TemporaryDirectory() as directory:
            hive = HiveSynergyV9(directory)
            result = hive.cycle(execute_read_only=False)
            self.assertEqual(result["protocol"], PROTOCOL)
            self.assertTrue(result["ledger"]["valid"])
            self.assertTrue(result["proposed"])
            self.assertTrue(all(task["action"] in {"health_snapshot", "tool_inventory"} for task in result["proposed"]))
            self.assertEqual(result["executed"], [])

    def test_read_only_execution_produces_hashed_receipts(self):
        with tempfile.TemporaryDirectory() as directory:
            hive = HiveSynergyV9(directory)
            result = hive.cycle(execute_read_only=True)
            self.assertTrue(result["executed"])
            for receipt in result["executed"]:
                self.assertEqual(len(receipt["result_sha256"]), 64)
                self.assertTrue((Path(directory) / "results" / f'{receipt["task_id"]}.json').exists())


if __name__ == "__main__":
    unittest.main()
