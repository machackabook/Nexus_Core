import math
import unittest
from dataclasses import replace

from gaia.nexus.governance import (
    AdmittanceVerdict, HashChain, PhaseState, build_four_lanes,
    euler_totient, evaluate_admittance, factorize, kick_drift_kick,
    modular_stride, verify_inverse, verify_opposing_pair,
)


class AdmittanceTests(unittest.TestCase):
    def test_all_true_is_green(self):
        keys = ("authorization", "capacity", "verification", "boundary", "provenance_privacy")
        self.assertEqual(evaluate_admittance({key: True for key in keys}).verdict,
                         AdmittanceVerdict.GREEN)

    def test_unknown_is_yellow_not_green(self):
        result = evaluate_admittance({"authorization": True})
        self.assertEqual(result.verdict, AdmittanceVerdict.YELLOW)
        self.assertEqual(len(result.unknown), 4)

    def test_failed_predicate_is_red(self):
        result = evaluate_admittance({"authorization": False})
        self.assertEqual(result.verdict, AdmittanceVerdict.RED)
        self.assertIn("authorization", result.failed)


class HamiltonianTests(unittest.TestCase):
    def test_harmonic_oscillator_kdk_step_is_finite(self):
        result = kick_drift_kick(PhaseState((1.0,), (0.0,)), 0.1,
                                 lambda q: (q[0],))
        self.assertAlmostEqual(result.q[0], 0.995)
        self.assertAlmostEqual(result.p[0], -0.09975)
        self.assertTrue(math.isfinite(result.q[0] + result.p[0]))

    def test_kdk_rejects_dimension_mismatch(self):
        with self.assertRaises(ValueError):
            kick_drift_kick(PhaseState((1.0,), (1.0, 2.0)), 0.1, lambda q: q)


class DualTraceTests(unittest.TestCase):
    def test_four_lane_orders_and_independent_tickets(self):
        lanes = build_four_lanes((1, 2, 3, 4), "case-7")
        self.assertEqual([lane.order for lane in lanes], ["1234", "4321", "4321", "1234"])
        self.assertEqual(len({lane.ticket_id for lane in lanes}), 4)
        self.assertTrue(verify_opposing_pair(lanes[0], lanes[1]))
        self.assertTrue(verify_opposing_pair(lanes[2], lanes[3]))

    def test_pair_mismatch_is_rejected(self):
        lanes = build_four_lanes((1, 2, 3), "case-8")
        altered = replace(lanes[1], items=(3, 1, 2))
        self.assertFalse(verify_opposing_pair(lanes[0], altered))


class InverseTests(unittest.TestCase):
    def test_right_and_left_inverse(self):
        forward = lambda x: (x + 9) % 97
        inverse = lambda y: (y - 9) % 97
        receipt = verify_inverse(21, inverse, forward, source_sample=12)
        self.assertTrue(receipt.accepted)
        self.assertTrue(receipt.left_inverse_passed)

    def test_non_inverse_is_rejected(self):
        receipt = verify_inverse(21, lambda y: y + 1, lambda x: x + 1)
        self.assertFalse(receipt.accepted)


class ResidueTests(unittest.TestCase):
    def test_primary_and_compact_moduli(self):
        self.assertEqual(factorize(97152), ((2, 7), (3, 1), (11, 1), (23, 1)))
        self.assertEqual(euler_totient(97152), 28160)
        self.assertEqual(factorize(1518), ((2, 1), (3, 1), (11, 1), (23, 1)))
        self.assertEqual(euler_totient(1518), 440)

    def test_coprime_stride_visits_every_index(self):
        self.assertEqual(tuple(modular_stride(28, 5)), tuple((i * 5) % 28 for i in range(28)))
        with self.assertRaises(ValueError):
            tuple(modular_stride(28, 14))


class ReceiptTests(unittest.TestCase):
    def test_hash_chain_verifies_and_detects_tampering(self):
        chain = HashChain()
        chain.append({"event": "observe", "value": 1})
        chain.append({"event": "validate", "value": 2})
        self.assertTrue(chain.verify())
        rows = list(chain.receipts)
        rows[0] = replace(rows[0], payload_digest="f" * 64)
        self.assertFalse(chain.verify(rows))


if __name__ == "__main__":
    unittest.main()
