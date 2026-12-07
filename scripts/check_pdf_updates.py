"""Compare the registered ICICI PDF and its public renewal listing with the reviewed edition."""
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from datetime import datetime, timezone
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
LISTING = "https://www.icicilombard.com/health-insurance/renew-online"


class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []

    def handle_data(self, data):
        if self.row is not None:
            self.row.append(data)

    def handle_endtag(self, tag):
        if tag == "tr" and self.row is not None:
            self.rows.append(" ".join(" ".join(self.row).split()))
            self.row = None


def check_listing(html, uin):
    table = Rows()
    table.feed(html)
    versions = set()
    for row in table.rows:
        if "complete health insurance" in row.lower() and re.search(r"\b4128\b", row):
            versions.update(re.findall(r"\bICIHLIP\d+V\d+\b", row.upper()))
    if not versions:
        return "unavailable"
    return "match" if versions == {uin} else "changed"


def get(url):
    request = Request(url, headers={"User-Agent": "PolicyTrap-Decoder/1.1 public wording check"})
    with urlopen(request, timeout=30) as response:
        data = response.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024:
            raise ValueError("source exceeds size limit")
        return data


def inspect(edition, fetch=get):
    checks = {}
    try:
        pdf = fetch(edition["url"])
        checks["pdf"] = "unavailable"
        if pdf.startswith(b"%PDF-"):
            digest = hashlib.sha256(pdf).hexdigest()
            checks["pdf"] = "match" if digest == edition["sha256"] else "changed"
    except (OSError, ValueError) as error:
        print("PDF unavailable:", type(error).__name__)
        checks["pdf"] = "unavailable"
    try:
        checks["listing"] = check_listing(fetch(LISTING).decode("utf-8", errors="replace"), edition["uin"])
    except (OSError, ValueError) as error:
        print("Listing unavailable:", type(error).__name__)
        checks["listing"] = "unavailable"
    return checks


def status_for(edition, checks, previous):
    # A later access failure must not hide a previously observed replacement.
    same = previous.get("reviewed_sha256") == edition["sha256"]
    if "changed" in checks.values() or (same and previous.get("state") == "changed"):
        state = "changed"
    elif all(value == "match" for value in checks.values()):
        state = "match"
    else:
        state = "unavailable"
    return {"uin": edition["uin"], "reviewed_sha256": edition["sha256"], "state": state,
            "checks": checks, "checked_at": datetime.now(timezone.utc).isoformat()}


if __name__ == "__main__":
    # This asset is generated after verifying the local PDF, UIN and both cited pages.
    module = (ROOT / "docs/deduction-rule.mjs").read_text(encoding="utf-8")
    edition = json.loads(module.split("export const edition = ", 1)[1].strip().removesuffix(";"))
    path = Path(sys.argv[1])
    previous = json.loads(path.read_text()) if path.exists() else {}
    report = status_for(edition, inspect(edition), previous)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report["state"], report["checks"])
