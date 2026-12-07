"""Run against docs/ served locally or an existing deployment. Uses only fictional amounts."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright


def run(base, chrome):
    with sync_playwright() as browsers:
        browser = browsers.chromium.launch(executable_path=chrome)
        page = browser.new_page(viewport={"width": 360, "height": 800})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base.rstrip("/") + "/")
        page.get_by_role("link", name="Check my deduction").first.click()
        page.locator("#policy").select_option("icici")
        page.wait_for_function("""() => /unconfirmed|matched|changed/.test(document.querySelector('#source-status').textContent)""")
        print("Source:", page.locator("#source-status").inner_text())
        page.locator("#confirm").check()
        if "changed" not in page.locator("#source-status").inner_text():
            assert page.locator("#bill").is_visible()
            for field, value in zip(["allowance", "charged", "days", "deducted"], ["5000","8000","3","25000"]):
                page.locator("#" + field).fill(value)
            page.locator("button[type=submit]").click()
            assert "₹9,000" in page.locator("#result h2").inner_text()
            assert page.locator("#result a").first.get_attribute("href").endswith(".pdf#page=5")
        source = Path(__file__).resolve().parents[1] / "data/raw_pdfs/icici_complete_health.pdf"
        page.locator("summary").click()
        page.locator("#file").set_input_files(source)
        page.get_by_text("Exact reviewed PDF verified.", exact=False).wait_for()
        assert page.locator("#bill").is_visible()
        requests = []
        page.on("request", lambda r: requests.append((r.method, r.url)))
        for inputs, amounts in [
            (("5,000", "8000", "3", "25000"), ("9,000", "16,000")),
            (("5000", "4000", "3", "7000"), ("0", "7,000")),
            (("5000", "8000", "3", "1000"), ("1,000", "0")),
            (("5000", "5000", "1", "0"), ("0", "0")),
            (("100.12", "100.13", "3", "0.05"), ("0.03", "0.02")),
        ]:
            for field, value in zip(["allowance", "charged", "days", "deducted"], inputs):
                page.locator("#" + field).fill(value)
            page.locator("button[type=submit]").click()
            assert "₹" + amounts[0] + " of the deduction" in page.locator("#result h2").inner_text()
            assert "beyond the room charge: ₹" + amounts[1] + "." in page.locator("#result").inner_text()
            links = page.locator("#result a").evaluate_all("links => links.map(a=>a.href)")
            assert links[0].startswith("blob:") and [url.rsplit("=", 1)[1] for url in links] == ["5", "32"]
        page.locator("#allowance").fill("")
        page.locator("button[type=submit]").click()
        assert page.locator("#allowance:invalid").count() == 1
        assert page.locator("#result").inner_text() == ""
        page.locator("#allowance").fill("1,2")
        page.locator("button[type=submit]").click()
        assert page.locator("#message").inner_text()
        page.locator("#clear").click()
        assert page.locator("#deducted").input_value() == ""
        assert not requests, requests
        page.locator("#file").set_input_files({"name":"different.pdf","mimeType":"application/pdf","buffer":b"%PDF-other edition"})
        page.get_by_text("Could not verify this as", exact=False).wait_for()
        assert page.locator("#bill").is_hidden()
        page.locator("#policy").select_option("other")
        assert page.locator("#other").is_visible() and page.locator("#bill").is_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        status = {"uin":"ICIHLIP23144V072223","reviewed_sha256":"07ab967d16cf1ad3e8863084d52d43d1b2449b3613ab220f5ea11c66788a18fe",
                  "state":"changed","checked_at":"2020-01-01T00:00:00Z"}
        page.route("**/policy-status/icici.json", lambda route: route.fulfill(json=status))
        status.update(state="unavailable", checked_at=datetime.now(timezone.utc).isoformat(),
                      reasons={"pdf":"http_403","listing":"http_403"}, last_match_at="2025-01-01T12:00:00Z")
        page.reload()
        page.locator("#policy").select_option("icici")
        page.get_by_text("ICICI declined the automated requests", exact=False).wait_for()
        assert "Both sources last matched" in page.locator("#source-status").inner_text()
        status.update(state="match", checked_at="2025-01-01T12:00:00Z")
        page.reload()
        page.locator("#policy").select_option("icici")
        page.get_by_text("over 48 hours old", exact=False).wait_for()
        status.update(state="changed")
        page.reload()
        page.locator("#policy").select_option("icici")
        page.get_by_text("The insurer’s source changed.", exact=False).wait_for()
        page.locator("#confirm").check()
        assert page.locator("#bill").is_hidden()
        page.locator("summary").click()
        page.locator("#file").set_input_files(source)
        page.get_by_text("Exact reviewed PDF verified.", exact=False).wait_for()
        assert page.locator("#bill").is_visible()
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--chrome")
    args = parser.parse_args()
    run(args.base, args.chrome)
