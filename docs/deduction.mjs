import { compare_deduction } from "./deduction-rule.mjs";
import { edition } from "./icici-edition.mjs";

const byId = id => document.getElementById(id);
const form = byId("form");
const statusUrl = "https://raw.githubusercontent.com/Diya-Gotecha/PolicyTrap-Decoder/policy-status/icici.json";
let online = "Checking the insurer’s published wording…";
let changed = false;
let checked = false;
let fileState = "empty";
let localUrl = "";
let fileVersion = 0;
let statusVersion = 0;
const money = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR", minimumFractionDigits: 0, maximumFractionDigits: 2});
const rupees = paise => money.format(paise / 100);

function resetResult() {
    byId("result").replaceChildren();
    byId("message").textContent = "";
}

function sourceLinks() {
    const box = document.createElement("span");
    box.append(edition.filename + " · ");
    for (const [key, label] of [["room", "Room limit"], ["claims", "Claim adjustments"]]) {
        const page = edition.pages[key];
        if (key === "claims") box.append(" · ");
        const link = document.createElement("a");
        link.href = (localUrl || edition.url) + "#page=" + page;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = label + " (PDF page " + page + ")";
        box.append(link);
    }
    return box;
}

function renderGate() {
    const selected = byId("policy").value;
    const verified = fileState === "match";
    const usable = selected === "icici" && byId("confirm").checked &&
        (verified || (checked && !changed && fileState === "empty"));
    byId("other").hidden = selected !== "other";
    byId("edition").hidden = selected !== "icici";
    byId("bill").hidden = !usable;
    byId("fields").disabled = !usable;
    byId("source-status").textContent = online;
    byId("sources").replaceChildren();
    if (verified || (!changed && fileState === "empty")) byId("sources").append(sourceLinks());
    if (!usable) resetResult();
}

async function checkSource() {
    const version = ++statusVersion;
    try {
        const response = await fetch(statusUrl, {credentials: "omit", cache: "no-store", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(8000)});
        if (!response.ok) throw Error();
        const status = await response.json();
        if (version !== statusVersion) return;
        if (status.reviewed_sha256 !== edition.sha256 || status.uin !== edition.uin) throw Error();
        const age = Date.now() - Date.parse(status.checked_at);
        if (status.state === "changed") {
            changed = true;
            online = "The insurer’s source changed. To use the older reviewed edition, verify your exact copy below. A new edition needs review.";
        } else if (status.state === "match" && age >= -300000 && age < 48 * 3600000) {
            changed = false;
            online = "The published PDF and listed policy version matched the reviewed edition on " +
                new Date(status.checked_at).toLocaleDateString("en-IN", {year:"numeric", month:"short", day:"numeric"}) + ".";
        } else if (!changed && Number.isFinite(age) && age >= -300000) {
            const date = value => new Date(value).toLocaleDateString("en-IN", {
                year: "numeric", month: "short", day: "numeric", timeZone: "Asia/Kolkata"
            });
            let detail = "The daily check could not confirm both sources.";
            if (age >= 48 * 3600000) detail = "The last report is over 48 hours old.";
            else if (status.reasons?.pdf === "http_403" && status.reasons?.listing === "http_403")
                detail = "ICICI declined the automated requests for its PDF and renewal table.";
            else if (status.checks?.pdf === "match") detail = "The PDF matched. The renewal listing could not be confirmed.";
            else if (status.checks?.listing === "match") detail = "The listed policy ID matched. The PDF could not be confirmed.";
            online = "Current publication status is unconfirmed. Last attempted " + date(status.checked_at) + ". " + detail;
            const lastMatch = Date.parse(status.last_match_at || (status.state === "match" ? status.checked_at : ""));
            if (Number.isFinite(lastMatch) && lastMatch <= Date.parse(status.checked_at)) {
                online += " Both sources last matched on " + date(lastMatch) + ".";
            }
            online += " You can verify your own copy below.";
        } else throw Error();
    } catch {
        if (version !== statusVersion) return;
        if (!changed) online = "Current publication status is unconfirmed. Use this reviewed edition only if your schedule and wording match. You can verify the PDF below.";
    }
    checked = true;
    renderGate();
}

function discardFile() {
    fileVersion++;
    if (localUrl) URL.revokeObjectURL(localUrl);
    localUrl = "";
    fileState = "empty";
    byId("file-status").textContent = "";
    byId("remove").hidden = true;
    resetResult();
}

byId("file").addEventListener("change", async () => {
    discardFile();
    const file = byId("file").files[0];
    const version = fileVersion;
    if (!file) { renderGate(); return; }
    fileState = "reading";
    byId("remove").hidden = false;
    byId("file-status").textContent = "Verifying this copy…";
    renderGate();
    try {
        if (file.size > 25 * 1024 * 1024) throw Error();
        const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", await file.arrayBuffer()));
        if (version !== fileVersion) return;
        if (Array.from(digest, b => b.toString(16).padStart(2,"0")).join("") !== edition.sha256) throw Error();
        localUrl = URL.createObjectURL(file.slice(0, file.size, "application/pdf"));
        fileState = "match";
        byId("file-status").textContent = "Exact reviewed PDF verified. Page links now open your local copy.";
    } catch {
        if (version !== fileVersion) return;
        fileState = "different";
        byId("file-status").textContent = "Could not verify this as the exact reviewed PDF. Use Read my policy for a different file.";
    }
    renderGate();
});
byId("remove").onclick = () => { byId("file").value = ""; discardFile(); byId("confirm").checked = false; renderGate(); };
byId("policy").onchange = () => {
    form.reset(); byId("confirm").checked = false; byId("file").value = ""; discardFile(); renderGate();
};
byId("confirm").onchange = renderGate;
byId("clear").onclick = () => { form.reset(); resetResult(); byId("allowance").focus(); };
form.addEventListener("input", resetResult);

function readMoney(id, positive) {
    const field = byId(id);
    const value = field.value.trim().replace(/^(?:₹|INR|Rs\.?)\s*/i, "");
    // Accept plain amounts and correctly grouped Indian or international amounts.
    const format = /^(?:\d+|\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/;
    const parts = value.replaceAll(",", "").split(".");
    const amount = Number(parts[0]) * 100 + Number((parts[1] || "").padEnd(2,"0"));
    if (!format.test(value) || !Number.isSafeInteger(amount) || amount > 99999999999 || (positive && !amount)) {
        field.focus();
        const labels = {allowance: "Daily room allowance", charged: "Daily room charge", deducted: "Insurer’s total deduction"};
        throw Error(labels[id] + " must be " + (positive ? "a positive amount" : "zero or a positive amount") +
            " up to ₹99,99,99,999.99. Use up to two decimal places, for example ₹5,000.50.");
    }
    return amount;
}
form.addEventListener("submit", event => {
    event.preventDefault();
    resetResult();
    if (byId("fields").disabled) return;
    try {
        const allowance = readMoney("allowance", true);
        const charged = readMoney("charged", true);
        const days = Number(byId("days").value);
        if (!/^\d{1,4}$/.test(byId("days").value.trim()) || days < 1) {
            byId("days").focus(); throw Error("Enter 1 to 9,999 whole days at this room rate.");
        }
        const deducted = readMoney("deducted", false);
        const [daily, gap, overlap, remainder] = compare_deduction(allowance, charged, days, deducted);
        const result = byId("result");
        const heading = document.createElement("h2");
        heading.textContent = rupees(overlap) + " of the deduction could be explained by the room charge";
        result.append(heading);
        const lines = [
            "Extra room cost: " + rupees(daily) + " per day × " + days + " = " + rupees(gap) + ".",
            "Insurer’s deduction: " + rupees(deducted) + ". Amount beyond the room charge: " + rupees(remainder) + "."
        ];
        if (deducted < gap) lines.push("The insurer deducted less than the extra room cost. Its settlement breakdown can confirm how much it attributed to the room.");
        if (remainder > 0) lines.push("Ask for the itemized deduction and hospital tariffs. Other services may vary by room category. This figure alone cannot establish what caused the balance.");
        lines.push("This comparison covers the room line only. The settlement letter determines how the insurer applied the deduction.");
        for (const text of lines) { const p = document.createElement("p"); p.textContent = text; result.append(p); }
        result.append(sourceLinks());
    } catch (error) { byId("message").textContent = error.message; }
});
byId("review-uin").textContent = edition.uin;
byId("review-note").textContent = "Wording reviewed on " + edition.reviewed +
    ". Room limit on PDF page " + edition.pages.room + " and claim adjustments on PDF page " + edition.pages.claims + ".";
byId("room-page").textContent = edition.pages.room;
byId("policy").disabled = false;
renderGate();
checkSource();
document.addEventListener("visibilitychange", () => { if (!document.hidden) checkSource(); });
