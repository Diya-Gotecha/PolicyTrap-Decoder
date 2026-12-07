import hashlib
import unittest
from urllib.error import HTTPError

from scripts.check_pdf_updates import LISTING, inspect, status_for
from src.agent.deduction import compare_deduction


class DeductionTests(unittest.TestCase):
    def test_comparisons_in_integer_paise(self):
        for given, expected in [
            ((500000, 800000, 3, 2500000), [300000, 900000, 900000, 1600000]),
            ((500000, 400000, 3, 700000), [0, 0, 0, 700000]),
            ((500000, 500000, 2, 0), [0, 0, 0, 0]),
            ((500000, 800000, 3, 100000), [300000, 900000, 100000, 0]),
            ((12, 13, 3, 5), [1, 3, 3, 2]),
        ]:
            with self.subTest(given=given):
                self.assertEqual(compare_deduction(*given), expected)


class SourceTests(unittest.TestCase):
    pdf = b"%PDF- reviewed test fixture"
    edition = {"url": "fixture", "sha256": hashlib.sha256(pdf).hexdigest(), "uin": "ICIHLIP23144V072223"}

    def check(self, pdf, uin, previous=None):
        html = f"<table><tr><td>ICICI Lombard Complete Health Insurance</td><td>4128</td><td>{uin}</td></tr></table>"
        checks, _ = inspect(self.edition, lambda url: html.encode() if url == LISTING else pdf)
        return status_for(self.edition, checks, previous or {})

    def test_published_sources_match(self):
        self.assertEqual(self.check(self.pdf, self.edition["uin"])["state"], "match")

    def test_listing_and_pdf_changes_are_detected_separately(self):
        for pdf, uin in [(self.pdf, "ICIHLIP99999V999999"), (b"%PDF-new", self.edition["uin"])]:
            self.assertEqual(self.check(pdf, uin)["state"], "changed")

    def test_unreadable_or_unknown_is_not_a_match(self):
        self.assertEqual(self.check(b"Access denied", self.edition["uin"])["state"], "unavailable")
        self.assertEqual(self.check(self.pdf, "")["state"], "unavailable")

    def test_failed_check_keeps_pending_review(self):
        previous = self.check(b"%PDF-new", self.edition["uin"])
        self.assertEqual(self.check(b"Access denied", "", previous)["state"], "changed")

    def test_denied_sources_record_the_response(self):
        def denied(url):
            raise HTTPError(url, 403, "Forbidden", {}, None)
        checks, reasons = inspect(self.edition, denied)
        self.assertEqual(set(checks.values()), {"unavailable"})
        self.assertEqual(reasons, {"pdf": "http_403", "listing": "http_403"})

    def test_outage_preserves_only_a_matching_editions_history(self):
        old = self.check(self.pdf, self.edition["uin"])
        old.pop("last_match_at")  # Also read the previous release's status format.
        outage = self.check(b"Access denied", "", old)
        self.assertEqual(outage["last_match_at"], old["checked_at"])
        self.assertEqual(self.check(b"Access denied", "", outage)["last_match_at"], old["checked_at"])
        old["uin"] = "older edition"
        self.assertIsNone(self.check(b"Access denied", "", old)["last_match_at"])
