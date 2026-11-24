"""
scripts/download_and_register_pdfs.py

Downloads the 6 production Indian health insurance Policy Wording PDFs into
data/raw_pdfs/ using browser-grade HTTP headers (Akamai WAF safe) and direct
streaming GET requests (avoiding HEAD 405 rejections), validates %PDF magic
bytes, computes SHA-256 digests, and atomically writes data/document_registry.json.
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGET_DIR = PROJECT_ROOT / "data" / "raw_pdfs"
REGISTRY_PATH = PROJECT_ROOT / "data" / "document_registry.json"
CHUNK_SIZE = 64 * 1024  # 64 KB streaming buffer

PDF_SOURCES = [
    {
        "doc_key": "icici_complete_health",
        "filename": "icici_complete_health.pdf",
        "insurer_id": "ICICI_LOMBARD",
        "plan_name": "ICICI Lombard Complete Health Insurance",
        "url": "https://www.icicilombard.com/docs/default-source/default-document-library/icihlip23144v072223-icici-lombard-complete-health-insurance.pdf",
    },
    {
        "doc_key": "icici_ihealth",
        "filename": "icici_ihealth.pdf",
        "insurer_id": "ICICI_LOMBARD",
        "plan_name": "Complete Health Insurance (iHealth)",
        "url": "https://www.icicilombard.com/docs/default-source/policy-wordings-product-brochure/complete-health-insurance-(ihealth)-new.pdf",
    },
    {
        "doc_key": "hdfc_optima_secure",
        "filename": "hdfc_optima_secure.pdf",
        "insurer_id": "HDFC_ERGO",
        "plan_name": "HDFC ERGO my:Optima Secure",
        "url": "https://customer-portal-assets.hdfcergo.com/documents/PolicyWordings_myOptimaSecure-76673175551.pdf",
    },
    {
        "doc_key": "hdfc_group_health",
        "filename": "hdfc_group_health.pdf",
        "insurer_id": "HDFC_ERGO",
        "plan_name": "HDFC ERGO Group Health Insurance",
        "url": "https://www.hdfcergo.com/documents/downloads/HEHI/HDFC-Group-Health-Insurance/HDFC-Group-Health-Insurance_Policy%20Wording.pdf",
    },
    {
        "doc_key": "niva_bupa_senior_first",
        "filename": "niva_bupa_senior_first.pdf",
        "insurer_id": "NIVA_BUPA",
        "plan_name": "Niva Bupa Senior First",
        "url": "https://transactions.nivabupa.com/pages/doc/policy_wording/Senior-First-Policy-Wording.pdf?v=1.1",
    },
    {
        "doc_key": "bajaj_health_care_plan1",
        "filename": "bajaj_health_care_plan1.pdf",
        "insurer_id": "BAJAJ_ALLIANZ",
        "plan_name": "Bajaj Allianz My Health Care Plan 1",
        "url": "https://www.bajajgeneralinsurance.com/download-documents/health-insurance/Health-PW/My-Health-Care-Plan1-PW.pdf",
    },
]

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}


def get_configured_session() -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=1.0,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=frozenset(["GET"]),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(BROWSER_HEADERS)
    return session


def compute_file_sha256_and_verify_pdf(file_path: Path) -> tuple[str, int]:
    hasher = hashlib.sha256()
    total_bytes = 0
    header_buf = bytearray()
    header_checked = False
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            if not header_checked:
                header_buf.extend(chunk)
                if len(header_buf) >= 5:
                    if not bytes(header_buf).startswith(b"%PDF-"):
                        raise ValueError(f"{file_path.name} does not start with %PDF- magic bytes")
                    header_checked = True
            hasher.update(chunk)
            total_bytes += len(chunk)
    if total_bytes == 0:
        raise ValueError(f"{file_path.name} is empty")
    if not header_checked:
        raise ValueError(f"{file_path.name} does not start with %PDF- magic bytes")
    return hasher.hexdigest(), total_bytes


def download_pdf(
    session: requests.Session,
    item: dict,
    target_file: Path,
    existing_entry: dict | None,
    force: bool,
) -> dict:
    doc_key = item["doc_key"]
    url = item["url"]

    if target_file.exists() and not force:
        try:
            local_hash, local_bytes = compute_file_sha256_and_verify_pdf(target_file)
            if existing_entry and existing_entry.get("sha256_hash") == local_hash:
                print(
                    f"[SKIP] [{doc_key}] Valid local PDF exists "
                    f"({round(local_bytes / 1024.0, 2)} KB, SHA: {local_hash[:12]}...)."
                )
                clean_entry = {k: v for k, v in existing_entry.items() if k != "last_error"}
                return {
                    **clean_entry,
                    "status": existing_entry.get("status", "downloaded"),
                }
            print(
                f"[SKIP] [{doc_key}] Valid local PDF exists "
                f"({round(local_bytes / 1024.0, 2)} KB); registering metadata."
            )
            return {
                "filename": item["filename"],
                "insurer_id": item["insurer_id"],
                "plan_name": item["plan_name"],
                "url": url,
                "sha256_hash": local_hash,
                "file_size_bytes": local_bytes,
                "file_size_kb": round(local_bytes / 1024.0, 2),
                "download_timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "downloaded",
            }
        except ValueError as err:
            print(f"[WARN] [{doc_key}] Existing file invalid ({err}); re-downloading.")

    print(f"[GET ] [{doc_key}] Downloading from {url}")
    t0 = time.time()
    part_file = target_file.with_suffix(".pdf.part")
    completed = False

    try:
        with session.get(url, stream=True, timeout=(10.0, 30.0)) as resp:
            resp.raise_for_status()

            hasher = hashlib.sha256()
            total_bytes = 0
            header_buf = bytearray()
            header_checked = False

            with open(part_file, "wb") as f:
                for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                    if not chunk:
                        continue
                    if not header_checked:
                        header_buf.extend(chunk)
                        if len(header_buf) >= 5:
                            if not bytes(header_buf).startswith(b"%PDF-"):
                                raise ValueError(
                                    f"Invalid PDF header from {url}. "
                                    f"First 24 bytes: {bytes(header_buf[:24])!r}"
                                )
                            header_checked = True
                    f.write(chunk)
                    hasher.update(chunk)
                    total_bytes += len(chunk)

        if total_bytes == 0:
            raise ValueError(f"Downloaded 0 bytes from {url}")
        if not header_checked:
            raise ValueError(
                f"Invalid PDF header from {url}. First 24 bytes: {bytes(header_buf[:24])!r}"
            )

        part_file.replace(target_file)
        completed = True
    finally:
        if not completed:
            part_file.unlink(missing_ok=True)

    elapsed = round(time.time() - t0, 2)
    file_size_kb = round(total_bytes / 1024.0, 2)
    sha256_hash = hasher.hexdigest()

    print(
        f"[ OK ] [{doc_key}] Saved {item['filename']} "
        f"({file_size_kb} KB in {elapsed}s, SHA: {sha256_hash[:12]}...)"
    )

    return {
        "filename": item["filename"],
        "insurer_id": item["insurer_id"],
        "plan_name": item["plan_name"],
        "url": url,
        "sha256_hash": sha256_hash,
        "file_size_bytes": total_bytes,
        "file_size_kb": file_size_kb,
        "download_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "downloaded",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download and register Indian health insurance policy PDFs."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if valid local PDFs already exist.",
    )
    args = parser.parse_args()

    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)

    registry: dict = {}
    if REGISTRY_PATH.exists():
        try:
            with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
                registry = json.load(f)
        except Exception:
            registry = {}

    session = get_configured_session()
    print("=" * 76)
    print("  PolicyTrap Decoder -- PDF Ingestion & SHA-256 Registry Pipeline")
    print("=" * 76)

    failures = 0
    for item in PDF_SOURCES:
        doc_key = item["doc_key"]
        target_path = TARGET_DIR / item["filename"]
        existing_entry = registry.get(doc_key)
        try:
            meta = download_pdf(
                session=session,
                item=item,
                target_file=target_path,
                existing_entry=existing_entry,
                force=args.force,
            )
            registry[doc_key] = meta
        except Exception as exc:
            failures += 1
            print(f"[ERR ] [{doc_key}] Failed: {exc}", file=sys.stderr)
            preserved = False
            if target_path.exists() and existing_entry and existing_entry.get("sha256_hash"):
                try:
                    local_hash, _ = compute_file_sha256_and_verify_pdf(target_path)
                    if local_hash == existing_entry.get("sha256_hash"):
                        registry[doc_key] = {
                            **existing_entry,
                            "last_error": str(exc),
                        }
                        preserved = True
                except Exception:
                    pass
            if not preserved:
                registry[doc_key] = {
                    "filename": item["filename"],
                    "insurer_id": item["insurer_id"],
                    "plan_name": item["plan_name"],
                    "url": item["url"],
                    "status": f"failed: {exc}",
                }

    temp_registry = REGISTRY_PATH.with_suffix(".json.tmp")
    with open(temp_registry, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)
    temp_registry.replace(REGISTRY_PATH)

    print("=" * 76)
    print(f"Registry written atomically to: {REGISTRY_PATH}")
    print(f"Total entries: {len(registry)} | Failures: {failures}")
    print("=" * 76)
    return 1 if failures > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
