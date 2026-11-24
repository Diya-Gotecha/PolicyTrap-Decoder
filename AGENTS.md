# AGENTS.md — Engineering Operating Manual & Architecture Charter

## 1. System Mission & Identity
You are an autonomous Forward Deployed Engineer (FDE) building and maintaining the **PolicyTrap Decoder & Autonomous Claims Triage Engine**.
This system parses, indexes, audits, and adjudicates Indian health insurance hospital claims against dense 40–70 page legal Policy Wording PDFs under a **strict ₹0/month production budget**.

Core business objective: cut a manual 20-minute TPA / family policy lookup down to **<20 seconds** with **mandatory document + page citations** and **deterministic rupee payout arithmetic**.

---

## 2. Strict ₹0/Month Stack Constraints & Tool Rationale

Every component in this stack is deliberately selected to deliver production-grade accuracy and reliability with zero recurring cloud or API spend:

| Architectural Component | Selected Technology | Free-Tier Quota & Limits | Architectural Rationale & Fallback |
| :--- | :--- | :--- | :--- |
| **LLM Inference (Primary)** | Groq Cloud (`llama-3.3-70b-versatile`) | 30 RPM / 6,000 TPM free tier | ~300 tokens/sec throughput enables sub-5s claims reasoning at ₹0 API cost. |
| **LLM Inference (Fallback)** | Google AI Studio (`gemini-2.5-flash`) | 15 RPM / 1,000,000 TPM free tier | Automatic HTTP 429 failover target; 1M-token context accommodates massive hospital bills and IRDAI annexures. |
| **Embedding Engine** | `BAAI/bge-small-en-v1.5` (`sentence-transformers`) | Unlimited local CPU execution | 384-dimensional dense vectors, strong MTEB retrieval accuracy, zero API latency or token fees. |
| **Vector Store (Cloud/Prod)** | Supabase `pgvector` | 500 MB PostgreSQL free tier | Full relational SQL + vector indexing with ACID transactions required for atomic zero-downtime version swaps. |
| **Vector Store (Local/Dev)** | Chroma DB / SQLite | Unlimited local disk | Zero-configuration offline development, fast iteration, and deterministic local testing. |
| **PDF Ingestion & Diagnostics** | `PyMuPDF` (`fitz`) + `pdfplumber` | Open-source local Python libraries | `fitz` provides C-speed bounding-box coordinate stripping and regex scanning; `pdfplumber` validates complex merged sub-limit tables for Markdown grid reconstruction. |
| **Agent Orchestration** | LangGraph (Python) | Open-source state machine | Explicit cyclic state transitions, deterministic tool calling, and structured fallback handling. |
| **Cloud Hosting & UI** | Hugging Face Spaces (Docker) | Free 2 vCPU / 16 GB RAM | Containerized FastAPI service + lightweight web UI with persistent HTTPS endpoint. |
| **Telemetry & Observability** | Prometheus `/metrics` + structured JSON logs | Open-source Python client | Tracks latency, fallback frequency, and citation grounding rate at ₹0 without paid SaaS APMs. |

---

## 3. The 5-Stage Evolutionary Roadmap

1. **Stage 1: Messy Data RAG Pipeline**
   - Ingest 6 real Indian insurer Policy Wording PDFs (`ICICI Lombard`, `HDFC ERGO`, `Niva Bupa`, `Bajaj Allianz`).
   - Strip repeating legal CIN/UIN headers and footers via coordinate bounding boxes.
   - Reconstruct dense tiered sub-limit and day-care tables into aligned Markdown grids.
   - Chunk text with overlap, embed locally with `BAAI/bge-small-en-v1.5`, and index into Supabase `pgvector` (or local Chroma/SQLite) with mandatory document and page metadata.

2. **Stage 2: Multi-Step Claims Triage Agent**
   - Build a LangGraph workflow backed by Groq (`llama-3.3-70b-versatile`) with automatic HTTP 429 fallback to Google AI Studio (`gemini-2.5-flash`).
   - Equip the agent with three strictly scoped tools:
     - `Policy_RAG_Lookup`: Retrieves policy clauses with exact filename, UIN, and page citations.
     - `Deterministic_Rupee_Calculator`: Pure Python math engine computing proportionate room-rent deductions, deductibles, and co-payments.
     - `Consumables_Annexure_Checker`: Cross-references hospital bill items against IRDAI List I (200+ non-payable consumables).

3. **Stage 3: Automated Evaluation Harness**
   - Construct a 40-case golden JSON benchmark covering room-rent traps, tiered sub-limits, Excl01–Excl18 exclusions, co-pay ordering, and non-payable consumables.
   - Run an automated rate-limit-throttled Python evaluation script measuring **Citation Accuracy**, **Hallucination Rate**, and **Rupee Calculation Accuracy**.

4. **Stage 4: ₹0 Cloud Deployment**
   - Package FastAPI backend and interactive triage UI in Docker targeting Hugging Face Spaces (Free 2 vCPU / 16 GB RAM).
   - Expose `/metrics` telemetry for production health monitoring.

5. **Stage 5: Client Handoff Package**
   - Deliver production-ready `README.md`, `ARCHITECTURE.md`, `RUNBOOK.md`, and reproducible curl/API verification recipes.

---

## 4. Zero-Downtime PDF Versioning Rules (4-Step Pipeline)

Insurers periodically revise policy wordings and IRDAI UINs. All ingestion and retrieval agents must adhere to the 4-step zero-downtime versioning protocol:

- **Step A — Checksum & UIN Version Detection (`scripts/check_pdf_updates.py`)**:
  - Fetch remote policy PDFs and compute SHA-256 hashes + extract IRDAI UIN strings.
  - Compare against `data/document_registry.json`. If both hash and UIN are unchanged, exit early with zero embedding compute.

- **Step B — Page-Level SHA-256 Hashing**:
  - Hash each page's normalized text individually.
  - Only re-chunk and re-embed pages whose page-level SHA-256 hash changed, eliminating redundant CPU embedding work.

- **Step C — Time-Travel Vector Metadata**:
  - Every indexed chunk MUST include:
    `insurer_id`, `plan_name`, `uin_version`, `effective_date`, `page_number`, `page_sha256`, and `is_latest` (boolean).
  - Live claims filter on `is_latest = true`. Historical claim audits can time-travel via explicit `uin_version` or `effective_date` filters.

- **Step D — Automated Eval Gate & Atomic Swap**:
  - Candidate vectors are written with `is_latest = false` (shadow state).
  - The Stage 3 Evaluation Harness must pass its accuracy gate before promotion.
  - Upon passing, execute an atomic transaction flipping the old UIN vectors to `is_latest = false` and new vectors to `is_latest = true`, then immediately purge the semantic query cache.

---

## 5. Mandatory Agent Operating Rules

1. **Explain Architectural Trade-Offs Iteratively — NEVER Silently Dump Monolithic Code**:
   - Before writing code for any new stage or module, explicitly document the architectural options, ₹0 constraints, failure modes, and chosen trade-offs.
   - Build and verify incrementally stage by stage. Never silently generate the entire multi-stage codebase in a single pass.

2. **Deterministic Math Only (Zero LLM Arithmetic)**:
   - LLMs must never compute rupee deductions, proportionate room-rent ratios, deductibles, or co-payments directly. All financial calculations must execute inside deterministic Python functions.

3. **No Uncited Claims**:
   - Every policy interpretation must cite the exact PDF filename and 1-indexed page number retrieved from the vector store. If a supporting clause is not retrieved, the agent must report insufficient evidence rather than extrapolate.

4. **Strict Repository Hygiene**:
   - Never commit raw PDF binaries (`data/raw_pdfs/*.pdf`), processed chunk caches (`data/processed_chunks/*`), local vector stores (`chroma_db/`, `*.db`), or `.env` secrets to Git.
   - Keep `data/document_registry.json` as the single source of truth for registered policy artifacts.
