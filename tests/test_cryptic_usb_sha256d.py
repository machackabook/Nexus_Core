import hashlib
import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from gaia.nexus.providers.cryptic_usb_sha256d import (
    MinerTransportError, _private_endpoint, validate_job, verify_receipt,
)


def receipt_fixture():
    nonce=3
    header=bytes(range(76))+nonce.to_bytes(4,"little")
    digest=hashlib.sha256(hashlib.sha256(header).digest()).digest()
    pow_value=int.from_bytes(digest,"little")
    return {
        "schema":"cryptic.usb-sha256d-receipt.v1","receipt_id":"r-1","job_id":"j-1",
        "network_id":"bitcoin-mainnet","adapter_id":"vendor-driver",
        "nonce_start":0,"nonce_end_exclusive":8,"header_hex":header.hex(),"nonce":nonce,
        "block_hash_display_order":digest[::-1].hex(),"pow_value_hex":f"{pow_value:064x}",
        "share_target_hex":"f"*64,"network_target_hex":"0"*63+"1","status":"WORK_VERIFIED",
        "pool_submission":"NOT_ATTEMPTED","network_acceptance":"NOT_ESTABLISHED",
        "chain_confirmation":"NOT_ESTABLISHED"
    }


class CrypticUsbProviderTests(unittest.TestCase):
    def test_private_ip_endpoint_is_required(self):
        self.assertEqual(_private_endpoint("https://192.168.1.25:9443"),("192.168.1.25",9443))
        with self.assertRaisesRegex(MinerTransportError,"miner_host_must_be_private_or_loopback"):
            _private_endpoint("https://8.8.8.8:9443")
        with self.assertRaisesRegex(MinerTransportError,"miner_host_must_be_https"):
            _private_endpoint("http://192.168.1.25:9443")

    def test_job_envelope_schema_and_nonce_range(self):
        job={"schema":"cryptic.usb-sha256d-job.v1","job_id":"j-1","network_id":"bitcoin-mainnet",
             "adapter_id":"vendor-driver","header_prefix_hex":bytes(76).hex(),
             "share_target_hex":"f"*64,"network_target_hex":"0"*63+"1",
             "nonce_start":0,"nonce_end_exclusive":8,"expires_at":2_000_000_000}
        self.assertEqual(validate_job(job)["job_id"],"j-1")
        with self.assertRaisesRegex(MinerTransportError,"nonce_range_invalid"):
            validate_job({**job,"nonce_end_exclusive":(1<<32)+1})

    def test_receipt_hash_is_recomputed_independently(self):
        proof=verify_receipt(receipt_fixture())
        self.assertTrue(proof["valid"])
        self.assertEqual(proof["status"],"WORK_VERIFIED")
        self.assertTrue(proof["share_target_met"])
        self.assertFalse(proof["network_target_met"])

    def test_pool_or_chain_claim_cannot_be_promoted_by_usb_receipt(self):
        item=receipt_fixture()
        item["chain_confirmation"]="CHAIN_CONFIRMED"
        with self.assertRaisesRegex(MinerTransportError,"chain_confirmation_requires_full_node_evidence"):
            verify_receipt(item)


if __name__=="__main__":
    unittest.main()
