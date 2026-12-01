"""Run the offline ICICI inpatient room-rent demo with a structured bill."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

from pypdf import PdfReader
from pypdf.errors import PdfReadError


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent.room_rent import ReviewNeeded, UIN, estimate_room_rent


PDF_NAME = "icici_complete_health.pdf"
REVIEWED_POLICY_SHA256 = "07ab967d16cf1ad3e8863084d52d43d1b2449b3613ab220f5ea11c66788a18fe"
CLAUSES = (
    (5, "Inpatient Treatment", ("Room Rent charges up to the limits", "differential billing",
                               "deductions are not applicable for ICU charges", "cost of diagnostics")),
    (32, "Claim Administration", ("If a room accommodation has been opted", "Investigation expenses")),
)


def verified_citations(root):
    registry = json.loads((root / "data/document_registry.json").read_text(encoding="utf-8"))
    pdf = root / "data/raw_pdfs" / PDF_NAME
    content = pdf.read_bytes()
    entry = registry.get("icici_complete_health", {})
    digest = sha256(content).hexdigest()
    if entry.get("filename") != PDF_NAME or entry.get("sha256_hash") != digest:
        raise ReviewNeeded("The local ICICI PDF does not match the policy registry.")
    if digest != REVIEWED_POLICY_SHA256:
        raise ReviewNeeded("The registered policy PDF has changed. Review its wording before estimating.")

    reader = PdfReader(BytesIO(content))
    citations = []
    for page, section, anchors in CLAUSES:
        if len(reader.pages) < page:
            raise ReviewNeeded(f"PDF page {page} is missing.")
        normalized = " ".join(reader.pages[page - 1].extract_text().casefold().split())
        # The PDF splits some words across glyphs during extraction.
        compact = normalized.replace(" ", "")
        if UIN.casefold() not in compact or any(
            anchor.casefold().replace(" ", "") not in compact for anchor in anchors
        ):
            raise ReviewNeeded(f"Could not verify {section} on PDF page {page}.")
        citations.append(f"{PDF_NAME}, PDF page {page} ({section}), UIN {UIN}\n"
                         f"  {pdf.as_uri()}#page={page}")
    return citations


def inr(paise):
    rupees, fraction = divmod(paise, 100)
    return f"INR {rupees:,}.{fraction:02}"


def print_estimate(estimate):
    print(f"Daily room charge {inr(estimate.actual_rate)} | eligible {inr(estimate.entitled_rate)}")
    print(f"Schedule evidence: {estimate.schedule_reference}")
    print(f"Hospital billing evidence: {estimate.billing_reference}")
    print()
    print("| Bill line | Billed | Eligible before room rent | Room-linked deduction | After room rent | Reason |")
    print("|---|---:|---:|---:|---:|---|")
    for line in estimate.lines:
        print(f"| {line.label} | {inr(line.billed)} | {inr(line.eligible_before_room_rent)} | "
              f"{inr(line.room_deduction)} | {inr(line.after_room_rent)} | {line.reason} |")
    print()
    print(f"Total hospital bill: {inr(sum(line.billed for line in estimate.lines))}")
    print(f"Room rent deduction: {inr(estimate.lines[0].room_deduction)}")
    print(f"Associated charge deductions: {inr(sum(line.room_deduction for line in estimate.lines[1:]))}")
    print(f"Total room-linked deductions: {inr(sum(line.room_deduction for line in estimate.lines))}")
    print(f"Reduction to available inpatient cover: {inr(estimate.subtotal - estimate.payout)}")
    print(f"Final payout estimate for this room-rent calculation: {inr(estimate.payout)}")
    print("Based on supplied eligible charges and available cover. Other claim terms require separate review.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", type=Path, default=ROOT / "evals/icici_sample_claim.json",
                        help="JSON file containing the policy schedule and itemized bill")
    args = parser.parse_args()
    try:
        citations = verified_citations(ROOT)
    except (ReviewNeeded, OSError, ValueError, PdfReadError) as error:
        print(f"Policy evidence unavailable: {error}", file=sys.stderr)
        return 2

    print("Verified sources")
    print("\n".join(citations))
    print()
    try:
        case = json.loads(args.case.read_text(encoding="utf-8-sig"), parse_float=str)
        print_estimate(estimate_room_rent(case))
    except (OSError, ValueError) as error:
        print(f"Review needed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
