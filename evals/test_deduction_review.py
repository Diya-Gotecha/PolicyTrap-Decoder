import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pypdf import PdfReader, PdfWriter
from scripts import review_icici as review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.edition = json.loads((review.ROOT / review.REGISTRY).read_text())[review.KEY]

    def test_public_asset_matches_review(self):
        self.assertEqual(review.asset(self.edition), (review.ROOT / review.ASSET).read_text())

    def test_source_must_match_or_be_explicitly_verified_offline(self):
        url = self.edition["url"]
        with patch("scripts.check_pdf_updates.get", return_value=b"%PDF-another"), self.assertRaises(ValueError):
            review.verify_source(url, "different")
        with patch("scripts.check_pdf_updates.get", side_effect=OSError("unavailable")):
            with patch("builtins.input", return_value=""), self.assertRaises(ValueError):
                review.verify_source(url, self.edition["sha256"])
            with patch("builtins.input", return_value="SOURCE"):
                review.verify_source(url, self.edition["sha256"])

    def test_reject_invalid_page_and_foreign_source(self):
        for changes in [{"pages": {"room": 0, "claims": 2}},
                        {"url": "https://www.icicilombard.com.example.org/policy.pdf"},
                        {"passages": {}}, {"reviewer": "  "}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                review.asset({**self.edition, **changes})

    def test_changed_rule_and_ambiguous_pages_stop_before_git(self):
        # Real PDF containers with synthetic text, so CI needs no insurer PDF.
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        passages = {"room": ("Room begins", "Room ends", review.digest(b"roombeginscapapplies")),
                    "claims": ("Claims begin", "Claims end", review.digest(b"claimsbegintariffsapply"))}
        title = "ICICI Lombard Complete Health Insurance ICIHLIP99999V123456 "
        def fixture(path, lines):
            writer = PdfWriter()
            font = DictionaryObject({NameObject("/Type"):NameObject("/Font"), NameObject("/Subtype"):NameObject("/Type1"),
                                     NameObject("/BaseFont"):NameObject("/Helvetica")})
            for line in lines:
                page = writer.add_blank_page(width=600, height=800)
                page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
                stream = DecodedStreamObject()
                stream.set_data(f"BT /F1 10 Tf 10 700 Td ({title}{line}) Tj ET".encode())
                page[NameObject("/Contents")] = writer._add_object(stream)
            writer.write(path)
        with TemporaryDirectory() as temp, patch.object(review, "PASSAGES", passages):
            pdf = Path(temp) / "candidate.pdf"
            room = "Room begins cap applies Room ends"
            claims = "Claims begin tariffs apply Claims end"
            fixture(pdf, ["Cover", room, claims])
            self.assertEqual(review.inspect_pdf(pdf)["pages"], {"room":2, "claims":3})
            for lines in [[room.replace("cap applies", "cap waived"), claims], [room, room, claims], [room]]:
                fixture(pdf, lines)
                with patch.object(review, "git") as git, self.assertRaises(ValueError):
                    review.review(pdf, self.edition["url"])
                git.assert_not_called()
            fixture(pdf, [room, claims])
            with patch.object(review, "git") as git, patch.object(review.webbrowser, "open"), \
                    patch("builtins.input", side_effect=["Tester", "room 1", ""]), self.assertRaises(ValueError):
                review.review(pdf, self.edition["url"])
            git.assert_not_called()

    @unittest.skipUnless((review.ROOT / "data/raw_pdfs/icici_complete_health.pdf").exists(), "local registered sample")
    def test_repaginated_registered_wording(self):
        source = review.ROOT / "data/raw_pdfs/icici_complete_health.pdf"
        with TemporaryDirectory() as temp:
            pdf = Path(temp) / "repaginated.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=600, height=800)
            writer.append(PdfReader(source))
            writer.write(pdf)
            identity = review.inspect_pdf(pdf)
            self.assertEqual(identity["pages"], {"room":6, "claims":33})
            self.assertNotEqual(identity["sha256"], review.digest(source.read_bytes()))
