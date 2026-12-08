"""Fictional end-to-end cases. Run with a Pages base URL and optionally --chrome."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EDITION = json.loads((ROOT / "data/document_registry.json").read_text())["icici_deduction_checker"]
FIELDS = ("allowance", "charged", "days", "deducted")
DEFAULT = ("5000", "8000", "3", "25000")
# name, allowance, charge, days, insurer deduction, maximum explained, balance
BILLS = [
    ("three-day upgrade", *DEFAULT, "9,000", "16,000"),
    ("room below allowance", "6000","4500","2","4000","0","4,000"),
    ("room exactly at allowance", "5000","5000","1","1800","0","1,800"),
    ("insurer accepted the whole bill", "5000","7000","2","0","0","0"),
    ("deduction exactly equals upgrade", "5000","8000","3","9000","9,000","0"),
    ("insurer deducted less than the gap", "5000","8000","3","1200","1,200","0"),
    ("single-night admission", "3500","4100","1","1300","600","700"),
    ("month at one daily rate", "2000","2100","30","4000","3,000","1,000"),
    ("room gap of one paise", "100.12","100.13","3","0.05","0.03","0.02"),
    ("one-paise deduction", "5000","5010","1","0.01","0.01","0"),
    ("fractional rupee daily rate", "5120.50","5122.75","4","15.25","9","6.25"),
    ("rupee symbol copied from schedule", "₹5,000","8000","1","7500","3,000","4,500"),
    ("INR pasted from statement", "5000","INR 7,500","2","8000","5,000","3,000"),
    ("Rs. prefix on settlement", "5000","8000","3","Rs. 25,000","9,000","16,000"),
    ("Indian lakh grouping", "5000","6000","10","1,25,000","10,000","1,15,000"),
    ("international thousands grouping", "5000","6000","10","125,000","10,000","1,15,000"),
    ("spaces copied around amount", " 5000 ","8000","1","4000","3,000","1,000"),
    ("padded whole-day count", "5000","5500","03","1600","1,500","100"),
]
# name, field and entered value. Each case starts with an otherwise valid bill.
INVALID = [
    ("schedule missing", "allowance",""), ("room charge missing","charged",""),
    ("days missing","days",""), ("settlement amount missing","deducted",""),
    ("unknown allowance entered as zero","allowance","0"), ("zero room charge","charged","0"),
    ("negative adjustment in deduction field","deducted","-100"), ("negative room charge","charged","-8000"),
    ("percentage entitlement","allowance","1%"), ("room category in amount field","allowance","single private"),
    ("unresolved lakh shorthand","deducted","2 lakh"), ("malformed comma grouping","charged","8,00"),
    ("fraction of a paise","charged","8000.001"), ("currency from another country","charged","USD 8000"),
    ("amount beyond supported range","deducted","1000000000"), ("partial day","days","1.5"),
    ("unconfirmed stay duration","days","0"), ("range of days","days","3-4"),
    ("exponential notation","days","1e2"), ("overlong day count","days","10000"),
]


def run(base, chrome):
    passed = []
    def record(name):
        assert name not in passed
        passed.append(name)
        print(f"{len(passed):02d}. PASS {name}", flush=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome)
        page = browser.new_page(viewport={"width":360, "height":800})
        page.set_default_timeout(8000)
        failures = []
        page.on("pageerror", lambda error: failures.append(str(error)))
        today = datetime.now(timezone.utc)
        normal = {"state":"match","checked_at":today.isoformat(), "uin":EDITION["uin"],
                  "reviewed_sha256":EDITION["sha256"], "checks":{"pdf":"match","listing":"match"}}
        status = normal.copy()
        page.route("**/policy-status/icici.json", lambda r: r.fulfill(json=status))
        page.goto(base.rstrip("/") + "/")
        page.get_by_role("link", name="Check my deduction").first.click()
        assert page.locator("#bill").is_hidden()
        record("first visit asks for a policy")
        page.locator("#policy").select_option("other")
        assert page.locator("#other a").get_attribute("href") == "./my-policy.html" and page.locator("#bill").is_hidden()
        record("different insurer leads to private reader")
        page.locator("#policy").select_option("icici")
        assert page.locator("#review-uin").inner_text() == EDITION["uin"] and page.locator("#bill").is_hidden()
        record("unconfirmed schedule keeps bill hidden")
        page.locator("#confirm").check()
        page.locator("#bill").wait_for()
        page.locator("#bill summary").click()
        assert page.get_by_text("ask the hospital for the daily tariff", exact=False).is_visible()
        record("category entitlement gives a way to find the rate")

        def submit(values):
            for field, value in zip(FIELDS, values):
                page.locator("#" + field).fill(value)
            page.locator("button[type=submit]").click()

        traffic = []
        page.on("request", lambda request: traffic.append(request.url))
        for name, allowance, charged, days, deducted, explained, balance in BILLS:
            submit([allowance, charged, days, deducted])
            assert page.locator("#result h2").inner_text().startswith("₹" + explained + " of"), name
            assert "beyond the room charge: ₹" + balance + "." in page.locator("#result").inner_text(), name
            record(name)
        links = page.locator("#result a").evaluate_all("links => links.map(a => a.href)")
        assert links == [EDITION["url"] + "#page=" + str(EDITION["pages"][k]) for k in ("room","claims")]
        record("settlement result cites both approved pages")
        page.locator("#charged").fill("9000")
        assert not page.locator("#result").inner_text()
        record("editing a charge clears an outdated estimate")
        for name, field, value in INVALID:
            values = list(DEFAULT)
            values[FIELDS.index(field)] = value
            submit(values)
            assert not page.locator("#result").inner_text(), name
            assert page.locator("#" + field).evaluate("el => el === document.activeElement"), name
            assert page.locator("#message").inner_text() or page.locator(":invalid").count(), name
            record(name)
        submit(DEFAULT)
        page.locator("#clear").click()
        assert all(not page.locator("#" + f).input_value() for f in FIELDS)
        assert not page.locator("#result").inner_text()
        record("clear figures removes the entire bill")
        submit(DEFAULT)
        page.locator("#confirm").uncheck()
        assert page.locator("#bill").is_hidden() and not page.locator("#result").text_content()
        record("withdrawing confirmation removes result")
        page.locator("#policy").select_option("other")
        page.locator("#policy").select_option("icici")
        assert not page.locator("#confirm").is_checked() and not page.locator("#charged").input_value()
        record("switching policies forgets the previous bill")
        assert not traffic, traffic
        record("entering correcting and clearing figures sends no requests")

        variants = [
            ("both insurer sources matched", {}, "matched the reviewed edition", True),
            ("both downloads refused", {"state":"unavailable","reasons":{"pdf":"http_403","listing":"http_403"}}, "declined the automated requests", True),
            ("PDF accessible but renewal table missing", {"state":"unavailable","checks":{"pdf":"match","listing":"unavailable"}}, "PDF matched", True),
            ("renewal table accessible but PDF missing", {"state":"unavailable","checks":{"pdf":"unavailable","listing":"match"}}, "listed policy ID matched", True),
            ("stale successful report", {"checked_at":(today-timedelta(days=4)).isoformat()}, "over 48 hours old", True),
            ("changed source pauses the preset", {"state":"changed"}, "source changed", False),
            ("old change report still pauses preset", {"state":"changed","checked_at":(today-timedelta(days=4)).isoformat()}, "source changed", False),
            ("monitor record for another UIN", {"uin":"unrelated"}, "unconfirmed", True),
            ("monitor record for another fingerprint", {"reviewed_sha256":"unrelated"}, "unconfirmed", True),
            ("failed check remembers prior match", {"state":"unavailable","last_match_at":(today-timedelta(days=3)).isoformat()}, "Both sources last matched", True),
        ]
        for name, change, expected, usable in variants:
            status.clear()
            status.update({**normal, **change})
            page.reload()
            page.locator("#policy").select_option("icici")
            page.wait_for_function("s => document.querySelector('#source-status').textContent.includes(s)", arg=expected)
            page.locator("#confirm").check()
            assert page.locator("#bill").is_visible() == usable, name
            record(name)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        record("checker fits a narrow mobile screen")
        assert not failures, failures
        browser.close()
    print(f"{len(passed)} end-to-end scenarios passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("--chrome")
    args = parser.parse_args()
    run(args.base, args.chrome)
