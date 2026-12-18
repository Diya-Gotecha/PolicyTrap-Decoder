# PolicyTrap Decoder & Autonomous Claims Triage Engine

Maintainers can verify a new public ICICI wording locally when the daily check is blocked. [Review and publish a wording update](MAINTAINER.md)

[Open the free PolicyTrap guide](https://diya-gotecha.github.io/PolicyTrap-Decoder/). Explore a synthetic hospital bill or ask about six reviewed ICICI room-rent topics. Optional topic matching uses FLAN-T5 Small on your device.


**Check your own bill.** Enter the daily allowance, daily room rate, days and total deduction to see what the direct room charge could explain. The checker runs on your device and links to the exact pages recorded for the reviewed ICICI edition. [Check my deduction](https://diya-gotecha.github.io/PolicyTrap-Decoder/deduction.html) · [Project handoff and roadmap](HANDOFF.md)

[![Cost: ₹0/month](https://img.shields.io/badge/Cost-₹0%2Fmonth-brightgreen.svg)](#5-₹0month-constraint--engineering-trade-offs)
[![Python: 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)]()

## Live architecture

The [family comparison](https://diya-gotecha.github.io/PolicyTrap-Decoder/family.html) checks each person separately against three reviewed variants. Each result uses the person’s age and the selected cover and room preferences. Optional condition details stay in the tab. The insurer confirms acceptance and family-floater eligibility. The comparison runs on GitHub Pages without accounts or a storage service. [Public sitemap](https://diya-gotecha.github.io/PolicyTrap-Decoder/sitemap.xml)

```mermaid
flowchart TD
    subgraph Release["Maintainer and GitHub"]
        PDF["Official wording PDF on maintainer device"] --> Inspect["Read UIN, hash file and locate both complete clauses"]
        Inspect --> Equivalent{"Supported passages match?"}
        Equivalent -->|No| Hold["Stop for rule review and tests"]
        Equivalent -->|Yes| Human["Maintainer reads both pages, confirms source and applicability"]
        Human --> PR["Review branch and pull request with public metadata"]
        PR --> CI["Validation and browser tests"]
        CI -->|Pass and merge| Site["GitHub Pages serves the checker and approved edition"]
        CI -->|Fail| Hold
        Monitor["Daily GitHub Action compares official PDF and renewal listing"] --> Status["Public status for this UIN and fingerprint"]
    end
    subgraph Device["Policyholder's browser"]
        Site --> Checklist["Education: family insurance checklist"]
        Site --> Sitemap["Public sitemap: six canonical URLs"]
        Site --> Reader
        Site --> Guide["Sample bill: precomputed Python scenarios and reviewed answers"]
        Site --> Compare["Plan comparison: age, cover and room preference filters"]
        Site --> Family["Family comparison: separate result for each person"]
        Family --> Evidence["Standard waiting periods and prospectus page links"]
        Site --> Choose["Select ICICI wording and confirm policy schedule"]
        Status --> Gate{"Known source change?"}
        Choose --> Gate
        Gate -->|Yes| Verify["Verify exact reviewed PDF locally to continue"]
        Verify -->|Match| Bill["Enter allowance, charged rate, days and deduction"]
        Verify -->|Different PDF| Reader["Read my policy: local PDF.js text and page search"]
        Gate -->|No known change| Bill
        Bill --> Math["Integer-paise arithmetic compiled from Python"]
        Math --> Result["Room difference, remaining deduction and two PDF page links"]
    end
```

**A one-minute interview walkthrough.** “A family received a ₹25,000 deduction. Their policy schedule allows ₹5,000 a day and the hospital charged ₹8,000 for three days. The browser calculates ₹9,000 in extra room cost. That leaves ₹16,000 to reconcile with the itemized settlement. I can open the exact room clause and claim-adjustments page to explain where the rule comes from. The figures and any selected PDF stay on the device.”

**Where AI fits.** The sample guide can optionally download FLAN-T5 Small to pick a reviewed answer topic. The personal PDF reader retrieves relevant text on-device and links to the source page. The deduction checker needs neither a model download nor a paid inference service. The separate comparison page filters three reviewed plan variants by the visitor’s preferences.

**What happens when ICICI is unavailable?** The checker displays the latest attempt and its uncertainty. The user can verify their edition locally. A detected replacement pauses the preset. A maintainer can review a new official copy offline and propose an update through Git. The historical sample remains tied to its original edition.

### What the end-to-end tests cover

| Journey | Browser scenarios | Examples |
| --- | ---: | --- |
| Choosing the policy | 4 | First visit, other insurer, missing confirmation, finding a category tariff |
| Checking a valid bill | 18 | No upgrade, partial deduction, one-paise difference, pasted INR and Indian comma grouping |
| Correcting invalid entries | 20 | Missing schedule, percentage entitlement, foreign currency, fractional days |
| Using and clearing results | 6 | Exact page links, edits, clearing figures, switching policies and checking network activity |
| Publication status | 10 | Matched, blocked, partial, stale, changed and wrong-edition reports |
| Mobile layout | 1 | Form and guidance fit a 360-pixel screen |

The 59 scenarios use fictional bills and controlled monitor responses. A separate browser test exercises the actual deployed status, verifies the reviewed PDF and rejects a different file. The release test also exercises the sample bill, comparison and private reader. To repeat the 59-case suite, serve `docs/` locally, install Python Playwright and Chromium, then run `python evals/real_life_browser.py http://127.0.0.1:8000`. Each passing scenario prints its name. [Scenario suite](evals/real_life_browser.py) · [PDF verification tests](evals/deduction-browser.py) · [Release journeys](evals/browser-release.test.cjs)

---

## 1. Problem Statement & Business Outcome

### The Pain Point
Hospitalized policyholders and Third-Party Administrator (TPA) desks routinely spend 20+ minutes manually cross-referencing itemized hospital bills against dense 40–70 page Indian health insurance Policy Wording PDFs. Crucial deduction triggers are buried in legal sub-clauses, multi-page tables, and regulatory annexures:
- **Proportionate Room-Rent Deductions**: Choosing a room above a 1% Sum Insured cap (e.g., ₹10,000/day vs. ₹5,000/day eligible) cascades a 50% deduction across surgeon, anesthetist, and OT charges.
- **Tiered Sub-Limit Tables**: Procedure-specific caps (e.g., cataract, joint replacement, modern robotic surgeries) override headline Sum Insured figures.
- **IRDAI Standard Exclusions (`Excl01`–`Excl18`)**: Mandatory waiting periods, pre-existing disease exclusions, and conditional exceptions.
- **200+ Non-Payable Consumables (IRDAI List I)**: Hospital miscellaneous charges (gloves, PPE, admission kits, syringes) disallowed unless a consumables rider is present.
- **Co-Pay & Aggregate Deductible Ordering**: Senior citizen co-pays and annual deductibles must execute in exact contractual order.

### Target outcomes
- **Triage latency target**: Bring manual claim and policy lookup from roughly 20 minutes to under 20 seconds. End-to-end benchmarks are pending.
- **Deterministic Rupee Precision**: Zero LLM-hallucinated math — all proportionate cuts, deductibles, and co-pays run through verified Python calculators.
- **Audit-Ready Grounding**: Every coverage decision and deduction cites the exact **PDF filename, IRDAI UIN, and page number**.

---

## 2. Planned System Architecture (Stages 1–4 + PDF Auto-Updater)

```mermaid
flowchart TD
    subgraph S1["Stage 1: Messy Data RAG Ingestion"]
        PDF["6 Real Insurer Policy PDFs<br/>(ICICI, HDFC ERGO, Niva Bupa, Bajaj)"]
        REG["data/document_registry.json<br/>(SHA-256, Size, Timestamp, Insurer ID)"]
        PDF --> REG
        REG --> PARSE["PyMuPDF (fitz) + pdfplumber Parser"]
        PARSE --> STRIP["Coordinate Legal Header/Footer & CIN/UIN Stripper"]
        STRIP --> TABLE["Markdown Sub-Limit Table Reconstructor"]
        TABLE --> CHUNK["Clause-Aware Semantic Chunker"]
        CHUNK --> EMBED["Local BAAI/bge-small-en-v1.5<br/>(384-dim CPU, ₹0 API Cost)"]
        EMBED --> VDB[("Supabase pgvector / Local Chroma<br/>(uin_version, page_number, is_latest)")]
    end

    subgraph S2["Stage 2: Multi-Step LangGraph Claims Agent"]
        BILL["Hospital Bill + Policy Selection"] --> API["FastAPI Gateway"]
        API --> GRAPH["LangGraph Stateful Triage Agent"]

        subgraph LLM["₹0 Multi-Provider LLM Router"]
            GROQ["Primary: Groq Llama-3.3-70B<br/>(~300 tok/s)"]
            GEMINI["Fallback: Gemini 2.5 Flash<br/>(1M Context)"]
            GROQ -.->|"HTTP 429 Rate Limit"| GEMINI
        end
        GRAPH <--> LLM

        subgraph TOOLS["Deterministic Agent Tools"]
            T1["Policy RAG Lookup<br/>(Document + Page Citations)"]
            T2["Deterministic Rupee Calculator<br/>(Proportionate Cut, Deductible, Co-Pay)"]
            T3["Consumables Annexure Checker<br/>(IRDAI List I 200+ Items)"]
        end
        GRAPH --> TOOLS
        T1 --> VDB
    end

    subgraph S3["Stage 3: Automated Eval Harness"]
        GOLD["40-Case Golden JSON Dataset"] --> RUNNER["Throttled Python Eval Runner"]
        RUNNER --> SCORE["Citation Accuracy | Hallucination Rate | Rupee Math Accuracy"]
    end

    subgraph UPDATER["Zero-Downtime PDF Auto-Updater"]
        CRON["Scheduled Check"] --> STEPA["Step A: check_pdf_updates.py<br/>(SHA-256 + UIN vs Registry)"]
        STEPA -->|"Changed"| STEPB["Step B: Page-Level SHA-256 Diff<br/>(Re-embed Modified Pages Only)"]
        STEPB --> STEPC["Step C: Shadow Index Insert<br/>(is_latest = false)"]
        STEPC --> STEPD{"Step D: Stage 3 Eval Gate<br/>Pass?"}
        STEPD -->|"Pass"| SWAP["Atomic Flip: old=false, new=true<br/>+ Purge Semantic Cache"]
        STEPD -->|"Fail"| HOLD["Quarantine Update & Alert"]
    end

    subgraph S4["Stage 4: ₹0 Cloud Deployment"]
        DOCK["Docker Container"] --> HF["Hugging Face Spaces<br/>(Free 2 vCPU / 16 GB RAM)"]
        HF --> METRICS["/metrics Telemetry Endpoint"]
    end

    GRAPH --> OUT["Itemized Rupee Payout + Mandatory Page Citations"]
    S2 --> S4
```

---

## 3. Production Benchmark Policy PDFs & Edge Cases

The pipeline is grounded against **6 real Indian health insurance Policy Wording PDFs** downloaded directly from insurer portals:

| # | Local Filename | Insurer | Policy Name & Detected UIN | Source URL | Core Policy Trap / Edge Case Tested |
|---|---|---|---|---|---|
| 1 | `icici_complete_health.pdf` | ICICI Lombard | Complete Health Insurance<br/>(`ICIHLIP23144V072223`) | [ICICI PDF](https://www.icicilombard.com/docs/default-source/default-document-library/icihlip23144v072223-icici-lombard-complete-health-insurance.pdf) | **Proportionate Room-Rent Deduction**: Exceeding room-rent cap triggers proportional cuts across associate medical expenses & ICU limits. |
| 2 | `icici_ihealth.pdf` | ICICI Lombard | Complete Health Insurance (iHealth)<br/>(`ICIHLIP20084V031920`) | [ICICI iHealth PDF](https://www.icicilombard.com/docs/default-source/policy-wordings-product-brochure/complete-health-insurance-(ihealth)-new.pdf) | **Tiered Sub-Limits & Day Care Lists**: 22 dense table pages; complex procedure sub-limits vs. 24-hour minimum hospitalization rules. |
| 3 | `hdfc_optima_secure.pdf` | HDFC ERGO | my:Optima Secure<br/>(`HDFHLIP26058V082526`) | [HDFC Optima PDF](https://customer-portal-assets.hdfcergo.com/documents/PolicyWordings_myOptimaSecure-76673175551.pdf) | **2x Secure & Plus Multipliers**: 69 pages, 86 tables; instant 2x coverage benefit, cumulative bonus compounding, and zero room-rent capping. |
| 4 | `hdfc_group_health.pdf` | HDFC ERGO | HDFC Group Health Insurance<br/>(`HDFHLGP21116V012021`) | [HDFC Group PDF](https://www.hdfcergo.com/documents/downloads/HEHI/HDFC-Group-Health-Insurance/HDFC-Group-Health-Insurance_Policy%20Wording.pdf) | **Corporate Schedule Overrides**: Employer-specific buffer limits, PED/maternity waiting-period waivers, and optional extensions. |
| 5 | `niva_bupa_senior_first.pdf` | Niva Bupa | Senior First<br/>(`NBHHLIP27053V022627`) | [Niva Bupa PDF](https://transactions.nivabupa.com/pages/doc/policy_wording/Senior-First-Policy-Wording.pdf?v=1.1) | **Senior Citizen Co-Pay & Deductible Ordering**: Mandatory co-pay (e.g., 20%) applied strictly after aggregate deductible subtraction. |
| 6 | `bajaj_health_care_plan1.pdf` | Bajaj Allianz | My Health Care Plan 1<br/>(`BAJHLIP26074V022526`) | [Bajaj PDF](https://www.bajajgeneralinsurance.com/download-documents/health-insurance/Health-PW/My-Health-Care-Plan1-PW.pdf) | **IRDAI Standard Exclusions (`Excl01`–`Excl18`) & Modern Treatments**: 53 pages, 42 tables; statutory exclusions plus 50% SI sub-limits on robotic/modern procedures. |

---

## 4. 4-Step Zero-Downtime PDF Versioning Pipeline

When insurers publish revised policy wordings, naive vector re-ingestion causes service downtime and corrupts historical claim audits. Our 4-step versioning pipeline prevents both:

### Step A: Document SHA-256 & UIN Version Check (`scripts/check_pdf_updates.py`)
Periodically checks insurer URLs, computes full-file SHA-256 digests, and extracts the IRDAI UIN. If both SHA-256 and UIN match `data/document_registry.json`, the pipeline aborts immediately with zero embedding cost.

### Step B: Page-Level SHA-256 Hashing
If a document changes, each page is hashed individually (`page_sha256`). Unchanged pages are retained as-is; only modified pages are re-parsed, re-chunked, and re-embedded—cutting CPU compute by up to 95% on minor endorsement revisions.

### Step C: Time-Travel Vector Metadata
Every vector record stores explicit temporal and regulatory provenance:
```json
{
  "insurer_id": "ICICI_LOMBARD",
  "plan_name": "ICICI Lombard Complete Health Insurance",
  "uin_version": "ICIHLIP23144V072223",
  "effective_date": "2023-07-22",
  "page_number": 14,
  "page_sha256": "e3b0c442...",
  "is_latest": true
}
```
- **Active Triage**: Queries enforce `is_latest == true`.
- **Historical Audit (Time-Travel)**: Queries filter by the policy's `uin_version` or `effective_date` active on the date of hospitalization.

### Step D: Stage 3 Eval Gate & Atomic Pointer Swap
1. Modified chunks are inserted in shadow state (`is_latest = false`).
2. The Stage 3 Automated Evaluation Harness runs against the shadow index.
3. Only upon passing citation and rupee-accuracy thresholds does an atomic database transaction flip prior UIN vectors to `is_latest = false` and new vectors to `is_latest = true`, followed by semantic cache invalidation.

---

## 5. ₹0/Month Constraint & Engineering Trade-Offs

| Layer | Typical Paid Enterprise Stack | Our ₹0/Month Stack | Engineering Trade-Off & Mitigation |
| :--- | :--- | :--- | :--- |
| **LLM Reasoning** | GPT-4o / Claude 3.5 Sonnet ($5–$15 / 1M tokens) | Groq `llama-3.3-70b-versatile` + Gemini `2.5-flash` Fallback | **Trade-Off**: Free-tier RPM/TPM limits.<br/>**Mitigation**: Intercept Groq HTTP 429 and fail over immediately to Gemini 2.5 Flash (1M TPM). |
| **Embeddings** | OpenAI `text-embedding-3-small` | Local `BAAI/bge-small-en-v1.5` (384-dim CPU) | **Trade-Off**: Local CPU/RAM usage during ingestion.<br/>**Mitigation**: Page-level SHA-256 diffing avoids re-embedding unchanged pages. |
| **Vector Database** | Pinecone / Weaviate Cloud ($70+/mo) | Supabase `pgvector` (500 MB Free) / Local Chroma | **Trade-Off**: 500 MB storage cap in free tier.<br/>**Mitigation**: Compact 384-dim embeddings + stripped legal boilerplate minimize row footprint. |
| **PDF Parsing** | LlamaParse / AWS Textract | `PyMuPDF` (`fitz`) + `pdfplumber` | **Trade-Off**: Requires custom geometric heuristics.<br/>**Mitigation**: Coordinate margin clipping + hybrid table extraction verified by `inspect_pdf_mess.py`. |
| **Hosting** | AWS ECS / Cloud Run | Hugging Face Spaces (2 vCPU / 16 GB RAM Free) | **Trade-Off**: Sleep on prolonged inactivity.<br/>**Mitigation**: Lightweight Docker image + `/metrics` health probe. |
| **Observability** | LangSmith / Datadog | Local Python Eval Harness + `/metrics` | **Trade-Off**: No paid SaaS trace dashboard.<br/>**Mitigation**: Structured JSON logs, Prometheus counters, and golden benchmark scorecards. |

---

## 6. Implementation Roadmap Checklist

- **Architecture, Spec & Repository Foundation (Tasks 1–5)** — ✅ **Done**
  - ✅ Engineering charter & ₹0 constraints (`AGENTS.md`)
  - ✅ System design & documentation (`README.md`)
  - ✅ Project directory scaffold & `.gitignore`
  - ✅ PDF acquisition & SHA-256 registry (`scripts/download_and_register_pdfs.py`, `data/document_registry.json`)
  - ✅ PDF mess & table/CIN/UIN diagnostic inspector (`scripts/inspect_pdf_mess.py`)
- **Stage 1: Messy Data RAG Pipeline** — 🔄 **In Progress**
  - ⬜ Coordinate-based repeating header/footer stripper (`src/ingestion/`)
  - ⬜ Markdown table grid converter (`src/ingestion/`)
  - ⬜ Local `BAAI/bge-small-en-v1.5` embedder & Supabase/Chroma indexer (`src/retrieval/`)
  - ⬜ FastAPI policy lookup endpoint with mandatory page citations (`src/api/`)
- **Stage 2: Multi-Step Claims Triage Agent** — **Room-rent prototype complete. Full workflow pending.**
  - ⬜ LangGraph workflow with Groq → Gemini 429 fallback (`src/agent/`)
  - ✅ Deterministic ICICI inpatient room-rent demo with a synthetic bill and 12 tests.
  - ⬜ Co-pays, deductibles, and additional claim rules.
  - ⬜ IRDAI List I consumables annexure checker
- **Stage 3: Automated Eval Harness** — ⬜ **Pending**
  - ⬜ 40-case golden JSON dataset (`evals/`)
  - ⬜ Throttled evaluation runner (citation, hallucination, rupee math accuracy)
- **Stage 4: ₹0 Cloud Deployment** — ⬜ **Pending**
  - ⬜ Hugging Face Spaces Dockerfile & `/metrics` telemetry
- **Stage 5: Client Handoff Package** — ⬜ **Pending**
  - ⬜ `ARCHITECTURE.md`, `RUNBOOK.md`, and end-to-end client verification pack

---

## 7. Quickstart (Current Stage: Scaffolding & PDF Diagnostics)

```powershell
# 1. Install PDF & HTTP dependencies
pip install requests pymupdf pdfplumber

# 2. Download all 6 insurer PDFs and generate data/document_registry.json
python scripts/download_and_register_pdfs.py

# 3. Run PyMuPDF + pdfplumber diagnostic inspection across all downloaded PDFs
python scripts/inspect_pdf_mess.py
```

## Local ICICI room-rent demo

Run an example inpatient bill against the registered ICICI policy wording. See the [demo guide](docs/icici-room-rent-demo.md) for commands, page citations, and instructions for another bill.

### Free guides for policyholders

- [How to compare health insurance for your family in India](https://diya-gotecha.github.io/PolicyTrap-Decoder/compare-health-insurance-checklist.html)
- [Check a health insurance room-rent deduction](https://diya-gotecha.github.io/PolicyTrap-Decoder/deduction.html)
- [Search your health insurance policy wording privately](https://diya-gotecha.github.io/PolicyTrap-Decoder/my-policy.html)
