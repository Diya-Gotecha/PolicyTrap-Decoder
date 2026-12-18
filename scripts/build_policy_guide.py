"""Build a local, self-contained guide from the verified policy and example bill."""
import json
from pathlib import Path

from icici_room_rent_demo import ROOT, PDF_NAME, verified_citations, estimate_room_rent


def build(root=ROOT):
    verified_citations(root)
    case = json.loads((root / "evals/icici_sample_claim.json").read_text(encoding="utf-8"))
    scenarios = []
    for rate in (4000, 5000, 7500, 10000):
        case["hospital_bill"]["actual_room_rate_inr"] = str(rate)
        estimate = estimate_room_rent(case)
        scenarios.append({
            "rate": rate, "payout": estimate.payout,
            "deductions": sum(line.room_deduction for line in estimate.lines),
            "billed": sum(line.billed for line in estimate.lines),
            "lines": [[line.label, line.billed, line.room_deduction, line.after_room_rent]
                      for line in estimate.lines],
        })
    data = {"scenarios": scenarios, "pdf": "data/raw_pdfs/" + PDF_NAME}
    template = (Path(__file__).resolve().parents[1] / "src/guide/guide.html").read_text(encoding="utf-8")
    output = root / "Policy guide.html"
    checklist = "compare-health-insurance-checklist.html"
    local_template = template.replace("__FAMILY_URL__", "docs/family.html").replace("__CHECKLIST_URL__", "docs/" + checklist)
    output.write_text(local_template.replace("__GUIDE_DATA__", json.dumps(data).replace("<", "\\u003c")), encoding="utf-8")
    registry = json.loads((root / "data/document_registry.json").read_text(encoding="utf-8"))
    public_data = {**data, "pdf": registry["icici_complete_health"]["url"],
                   "modelWorker": "./policy-model.js"}
    public_dir = root / "docs"
    public_dir.mkdir(exist_ok=True)
    (public_dir / "index.html").write_text(
        template.replace("__FAMILY_URL__", "./family.html").replace("__CHECKLIST_URL__", "./" + checklist).replace("__GUIDE_DATA__", json.dumps(public_data).replace("<", "\\u003c")),
        encoding="utf-8",
    )
    return output


if __name__ == "__main__":
    print(build())
