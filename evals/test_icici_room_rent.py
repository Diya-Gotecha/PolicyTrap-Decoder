"""Regression checks for the ICICI room-rent estimate and source verification."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.icici_room_rent_demo import PDF_NAME, verified_citations
from src.agent.room_rent import ReviewNeeded, estimate_room_rent


ROOT = Path(__file__).resolve().parents[1]


class RoomRentTests(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((ROOT / "evals/icici_sample_claim.json").read_text(encoding="utf-8"))
        self.schedule = self.case["policy_schedule"]
        self.bill = self.case["hospital_bill"]

    def test_above_cap_with_mixed_tariffs(self):
        result = estimate_room_rent(self.case)
        self.assertEqual([line.room_deduction for line in result.lines],
                         [1_000_000, 2_000_000, 1_000_000, 0, 0, 0])
        self.assertEqual(result.payout, 6_000_000)

    def test_within_room_cap(self):
        for room_rate, payout in [("5000", 9_000_000), ("4000", 8_800_000)]:
            with self.subTest(room_rate=room_rate):
                self.bill["actual_room_rate_inr"] = room_rate
                result = estimate_room_rent(self.case)
                self.assertTrue(all(line.room_deduction == 0 for line in result.lines))
                self.assertEqual(result.payout, payout)

    def test_flat_hospital_tariffs_only_reduce_room_line(self):
        for item in self.bill["items"]:
            item["varies_by_room_category"] = False
        result = estimate_room_rent(self.case)
        self.assertEqual(result.lines[0].room_deduction, 1_000_000)
        self.assertTrue(all(line.room_deduction == 0 for line in result.lines[1:]))
        self.assertEqual(result.payout, 9_000_000)

    def test_icu_charge_is_not_prorated(self):
        self.bill["items"].append({"description": "ICU", "category": "icu", "billed_inr": "9000",
                                   "eligible_before_room_rent_inr": "8000", "varies_by_room_category": True})
        result = estimate_room_rent(self.case)
        self.assertEqual(result.lines[-1].room_deduction, 0)
        self.assertEqual(result.payout, 6_800_000)

    def test_missing_room_entitlement(self):
        del self.schedule["eligible_room_rate_inr"]
        with self.assertRaisesRegex(ReviewNeeded, "eligible daily room rate"):
            estimate_room_rent(self.case)

    def test_wrong_policy_version(self):
        self.schedule["uin"] = "OTHER"
        with self.assertRaisesRegex(ReviewNeeded, "applicable policy schedule"):
            estimate_room_rent(self.case)

    def test_missing_tariff_evidence(self):
        del self.bill["items"][0]["varies_by_room_category"]
        with self.assertRaisesRegex(ReviewNeeded, "hospital tariffs"):
            estimate_room_rent(self.case)

    def test_room_linked_diagnostics_require_review(self):
        self.bill["items"][-1]["varies_by_room_category"] = True
        with self.assertRaisesRegex(ReviewNeeded, "pages 5 and 32"):
            estimate_room_rent(self.case)

    def test_available_cover_caps_payout(self):
        self.schedule["available_inpatient_cover_inr"] = "45000"
        result = estimate_room_rent(self.case)
        self.assertEqual(result.subtotal, 6_000_000)
        self.assertEqual(result.payout, 4_500_000)

    def test_proration_rounds_half_up_to_paise(self):
        self.bill["items"][0]["eligible_before_room_rent_inr"] = "0.01"
        result = estimate_room_rent(self.case)
        self.assertEqual(result.lines[1].after_room_rent, 1)

    def test_verified_pdf_pages(self):
        citations = verified_citations(ROOT)
        self.assertEqual(len(citations), 2)
        self.assertIn(f"{PDF_NAME}, PDF page 5 (Inpatient Treatment)", citations[0])
        self.assertIn("#page=5", citations[0])
        self.assertIn(f"{PDF_NAME}, PDF page 32 (Claim Administration)", citations[1])
        self.assertIn("#page=32", citations[1])

    def test_unverified_pdf_is_rejected_before_parsing(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data/raw_pdfs").mkdir(parents=True)
            (root / "data/raw_pdfs" / PDF_NAME).write_bytes(b"unverified policy")
            (root / "data/document_registry.json").write_text(json.dumps({
                "icici_complete_health": {"filename": PDF_NAME, "sha256_hash": "different"}
            }), encoding="utf-8")
            with self.assertRaisesRegex(ReviewNeeded, "does not match the policy registry"):
                verified_citations(root)


if __name__ == "__main__":
    unittest.main()
