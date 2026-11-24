"""
scripts/inspect_pdf_mess.py

Diagnostic inspector for downloaded Indian health insurance Policy Wording PDFs.
Combines PyMuPDF (pymupdf / fitz) for C-speed page counting, margin coordinate
header/footer stripping analysis, and MCA CIN / IRDAI UIN regex scanning with
pdfplumber for per-page table detection and structural cell validation
(flushing page caches to keep memory footprint low).
"""

import re
import sys
from collections import Counter
from pathlib import Path

import pdfplumber
import pymupdf as fitz

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGET_DIR = PROJECT_ROOT / "data" / "raw_pdfs"

# Regulatory identifiers: MCA CIN (21 chars) and IRDAI UIN
CIN_PATTERN = re.compile(r"\b([LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})\b")
UIN_PATTERN = re.compile(r"\b([A-Z]{3,5}[A-Z]{2}[A-Z]{2}\d{4,6}[vV]\d{4,8})\b")
CONTEXT_UIN_PATTERN = re.compile(
    r"(?:UIN|Unique\s+Identification\s+No\.?)[:\s\-#]*((?=[A-Z0-9\/\-]*\d)[A-Z0-9\/\-]{10,28})",
    re.IGNORECASE,
)

_MONTHS_PATTERN = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)


def normalize_edge_text(text: str) -> str:
    """Normalize margin text by stripping volatile page numbers, dates, and punctuation debris."""
    cleaned = re.sub(r"\bpage\s*\d+(?:\s*(?:of|/)\s*\d+)?\b", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b\d+\s*/\s*\d+\b", "", cleaned)
    cleaned = re.sub(r"\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b", "", cleaned)
    cleaned = re.sub(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", "", cleaned)
    cleaned = re.sub(r"\b\d{1,4}\.\d{1,2}\.\d{1,4}\b", "", cleaned)
    cleaned = re.sub(
        rf"\b\d{{1,2}}(?:st|nd|rd|th)?[\s,\-]*{_MONTHS_PATTERN}[\s,\-]*\d{{2,4}}\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        rf"\b{_MONTHS_PATTERN}[\s,\-]+\d{{1,2}}(?:st|nd|rd|th)?(?:[\s,]+\d{{2,4}})?\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        rf"\b{_MONTHS_PATTERN}[\s,]+\d{{4}}\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\b\d+\b", "", cleaned)
    cleaned = re.sub(r"\s*\.\s*\.+", ".", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"^[\s|/\-,;:]+|[\s|/\-,]+$", "", cleaned).strip()
    return cleaned


def analyze_pdf_document(pdf_path: Path) -> dict:
    file_size_kb = round(pdf_path.stat().st_size / 1024.0, 2)

    headers_counter: Counter[str] = Counter()
    footers_counter: Counter[str] = Counter()
    found_cins: set[str] = set()
    found_uins: set[str] = set()
    edge_uin_hits: set[str] = set()

    # Phase 1: Fast PyMuPDF (fitz) full-document pass for page count, headers/footers, CIN/UIN
    with fitz.open(pdf_path) as doc:
        total_pages = doc.page_count
        for page_idx in range(total_pages):
            page = doc[page_idx]
            rect = page.rect
            w, h = rect.width, rect.height

            top_clip = fitz.Rect(0, 0, w, h * 0.10)
            bottom_clip = fitz.Rect(0, h * 0.90, w, h)

            raw_header = page.get_text("text", clip=top_clip)
            raw_footer = page.get_text("text", clip=bottom_clip)
            full_text = page.get_text("text")

            page_header_lines: set[str] = set()
            for raw_line in raw_header.splitlines():
                stripped = raw_line.strip()
                if not stripped:
                    continue
                norm_line = normalize_edge_text(stripped)
                if len(norm_line) > 5:
                    page_header_lines.add(norm_line)
            for line in page_header_lines:
                headers_counter[line] += 1

            page_footer_lines: set[str] = set()
            for raw_line in raw_footer.splitlines():
                stripped = raw_line.strip()
                if not stripped:
                    continue
                norm_line = normalize_edge_text(stripped)
                if len(norm_line) > 5:
                    page_footer_lines.add(norm_line)
            for line in page_footer_lines:
                footers_counter[line] += 1

            for cin in CIN_PATTERN.findall(full_text):
                found_cins.add(cin)
            for uin in UIN_PATTERN.findall(full_text):
                found_uins.add(uin)
            for edge_txt in (raw_header, raw_footer):
                for uin in UIN_PATTERN.findall(edge_txt):
                    edge_uin_hits.add(uin)
                for cuin in CONTEXT_UIN_PATTERN.findall(edge_txt):
                    if len(cuin.strip()) >= 10:
                        edge_uin_hits.add(cuin.strip())

            if not found_uins:
                for cuin in CONTEXT_UIN_PATTERN.findall(full_text):
                    if len(cuin.strip()) >= 10:
                        found_uins.add(cuin.strip())

    # Phase 2: pdfplumber full-document pass for accurate table counts per page
    tables_per_page: dict[int, int] = {}
    total_tables = 0
    with pdfplumber.open(pdf_path) as pdoc:
        for idx, ppage in enumerate(pdoc.pages):
            ptabs = ppage.find_tables()
            tcount = len(ptabs)
            if tcount > 0:
                tables_per_page[idx + 1] = tcount
                total_tables += tcount
            ppage.flush_cache()

    # Phase 3: Cross-check first table-bearing page with PyMuPDF find_tables()
    fitz_spot_check = "N/A"
    if tables_per_page:
        sample_pnum = next(iter(tables_per_page))
        with fitz.open(pdf_path) as doc:
            ftabs = doc[sample_pnum - 1].find_tables()
            fcnt = len(ftabs.tables) if hasattr(ftabs, "tables") else 0
            fitz_spot_check = f"p{sample_pnum}: pdfplumber={tables_per_page[sample_pnum]}, fitz={fcnt}"

    repeat_threshold = max(3, int(total_pages * 0.25))
    repeating_headers = [
        {"text": text[:95], "count": cnt, "pct": round(cnt / total_pages * 100, 1)}
        for text, cnt in headers_counter.most_common(3)
        if cnt >= repeat_threshold
    ]
    repeating_footers = [
        {"text": text[:95], "count": cnt, "pct": round(cnt / total_pages * 100, 1)}
        for text, cnt in footers_counter.most_common(3)
        if cnt >= repeat_threshold
    ]

    if total_pages > 45 or total_tables > 25:
        complexity = "HIGH (Dense multi-page policy & annexure tables)"
    elif total_pages > 20 or total_tables > 10:
        complexity = "MEDIUM (Standard policy wording + schedule tables)"
    else:
        complexity = "LOW (Compact policy document)"

    return {
        "filename": pdf_path.name,
        "file_size_kb": file_size_kb,
        "total_pages": total_pages,
        "cins": sorted(found_cins),
        "uins": sorted(found_uins),
        "edge_uins": sorted(edge_uin_hits),
        "total_tables": total_tables,
        "tables_per_page": tables_per_page,
        "fitz_spot_check": fitz_spot_check,
        "repeating_headers": repeating_headers,
        "repeating_footers": repeating_footers,
        "complexity": complexity,
    }


def print_diagnostic_report(results: list[dict]) -> None:
    width = 92
    print("\n" + "=" * width)
    print("  POLICYTRAP DECODER -- PDF MESS & INGESTION DIAGNOSTIC REPORT (PyMuPDF + pdfplumber)")
    print("=" * width)

    for doc in results:
        print(f"\n┌─ [DOCUMENT] {doc['filename']}")
        print(
            f"│  • Size: {doc['file_size_kb']} KB | Total Pages: {doc['total_pages']} | "
            f"Complexity: {doc['complexity']}"
        )
        print(f"│  • MCA CIN Patterns : {', '.join(doc['cins']) if doc['cins'] else 'None detected'}")
        print(f"│  • IRDAI UIN Codes  : {', '.join(doc['uins']) if doc['uins'] else 'None detected'}")
        if doc["edge_uins"]:
            print(f"│  • Header/Footer UIN: {', '.join(doc['edge_uins'])}")

        print(
            f"│  • Table Detection  : {doc['total_tables']} tables across "
            f"{len(doc['tables_per_page'])}/{doc['total_pages']} pages "
            f"(Spot check: {doc['fitz_spot_check']})"
        )
        if doc["tables_per_page"]:
            per_page_str = ", ".join(
                f"p{p}:{cnt}" for p, cnt in doc["tables_per_page"].items()
            )
            print(f"│  • Table Count/Page : {per_page_str}")
        else:
            print("│  • Table Count/Page : None detected")

        print("│  • Repeating Legal Headers (>=25% pages):")
        if doc["repeating_headers"]:
            for h in doc["repeating_headers"]:
                print(f"│    - [{h['count']}/{doc['total_pages']} pages | {h['pct']}%] \"{h['text']}\"")
        else:
            print("│    - None detected above repetition threshold")

        print("│  • Repeating Legal Footers (>=25% pages):")
        if doc["repeating_footers"]:
            for f in doc["repeating_footers"]:
                print(f"│    - [{f['count']}/{doc['total_pages']} pages | {f['pct']}%] \"{f['text']}\"")
        else:
            print("│    - None detected above repetition threshold")
        print("└" + "─" * (width - 1))

    print("\n" + "=" * width)
    print("                              EXECUTIVE SUMMARY MATRIX")
    print("=" * width)
    print(
        f"{'Filename':<28} | {'Pages':<5} | {'Size KB':<8} | "
        f"{'Tables':<6} | {'Tbl Pgs':<7} | {'Primary UIN':<20}"
    )
    print("-" * width)
    for doc in results:
        uin_str = doc["uins"][0] if doc["uins"] else "None"
        print(
            f"{doc['filename'][:28]:<28} | {doc['total_pages']:<5} | "
            f"{doc['file_size_kb']:<8} | {doc['total_tables']:<6} | "
            f"{len(doc['tables_per_page']):<7} | {uin_str[:20]:<20}"
        )
    print("=" * width)
    print("Diagnostic inspection complete. Ready for Stage 1 Ingestion Pipeline.")
    print("=" * width + "\n")


def main() -> int:
    if not TARGET_DIR.exists():
        print(
            f"Directory {TARGET_DIR} not found. Run scripts/download_and_register_pdfs.py first.",
            file=sys.stderr,
        )
        return 1

    pdf_files = sorted(TARGET_DIR.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in {TARGET_DIR}.", file=sys.stderr)
        return 1

    results = []
    failures: list[tuple[str, str]] = []
    total = len(pdf_files)
    for idx, pdf_path in enumerate(pdf_files, start=1):
        print(f"[{idx}/{total}] Inspecting {pdf_path.name}...", flush=True)
        try:
            results.append(analyze_pdf_document(pdf_path))
        except Exception as exc:
            print(f"Error inspecting {pdf_path.name}: {exc}", file=sys.stderr)
            failures.append((pdf_path.name, str(exc)))

    if results:
        print_diagnostic_report(results)

    if failures:
        print("\nOverall Inspection Summary (with failures):", file=sys.stderr)
        print(
            f"  Succeeded: {len(results)}/{total} | Failed: {len(failures)}/{total}",
            file=sys.stderr,
        )
        for fname, err in failures:
            print(f"  - {fname}: {err}", file=sys.stderr)
        return 1

    print(f"Overall Inspection Summary: {len(results)}/{total} PDFs inspected successfully, 0 failed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
