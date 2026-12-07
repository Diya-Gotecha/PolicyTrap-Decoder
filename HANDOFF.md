# PolicyTrap Decoder | Project handoff and roadmap

**Status as of 8 December 2026** · The private ICICI deduction checker is live. The wording review confirmed the relevant clauses on PDF pages 5 and 32 and the UIN listed for product 4128. ICICI declined the automated downloads. The checker distinguishes that dated review from the daily file comparison and shows a previous successful comparison date when one exists.

## The problem

An itemized hospital bill and a health insurance policy can tell very different stories. A room above the eligible rate may change the reimbursable amount for some associated charges. PolicyTrap Decoder is a portfolio project exploring how to make those deductions traceable to an exact policy page and auditable down to the paise.

## What is built

**Live personal deduction checker.** The ICICI Health Shield checker compares a settlement deduction with the extra cost of a single ordinary room rate. It uses integer paise and caps the amount it can explain at the insurer’s stated deduction. The browser can verify the exact reviewed PDF locally and open its original pages. Other files can use the private policy reader. [Try the checker](https://diya-gotecha.github.io/PolicyTrap-Decoder/deduction.html)

The public repository checks the registered PDF and ICICI’s renewal table for product 4128 daily. The result is a small public status file on the `policy-status` branch. Outages and checks older than 48 hours display an unconfirmed status. A detected change disables the preset until review, while an exact local copy can still be used for the historical edition. A policy sold at another URL or under a different product code needs separate discovery and review. To approve a changed edition, verify its UIN, effective wording, page numbers, schedule rules and tests, update the registry and reviewed fingerprint, then rebuild with `python scripts/build_deduction.py` (pypdf and pscript 0.8.1). Confirm the published edition and status after release. [Monitor runs](https://github.com/Diya-Gotecha/PolicyTrap-Decoder/actions/workflows/icici-wording.yml)

1. **Policy corpus and diagnostics.** Download and register six insurer policy wordings with SHA-256 fingerprints. A separate inspection script detects tables, repeated headers and footers, and policy identifiers. The earlier inspection recorded 237 pages and 221 detected tables. The original PDFs stay local, and their download sources are listed in the registry.
2. **Working ICICI room-rent demo.** The local Python command accepts a structured schedule and itemized inpatient bill. It verifies the reviewed ICICI Lombard Complete Health Insurance PDF, UIN `ICIHLIP23144V072223`, and cites PDF pages 5 and 32. It calculates the direct room cap, prorates eligible room-dependent charges and applies the supplied available inpatient cover.
3. **Review and verification.** Money is calculated in integer paise. Flat tariffs and charges exempt from room-linked proration retain their supplied eligible amounts. The demo withholds a number when required schedule or tariff information is missing, or when room-dependent diagnostic charges need review. Twelve automated tests cover the calculation, evidence checks, rounding, available cover, and real PDF page verification.

## A worked example

In the synthetic claim, the hospital charges ₹10,000 per day for two days against a ₹5,000 daily room allowance. The room line drops by ₹10,000. A room-dependent surgeon fee drops by ₹20,000 and the operating theatre fee by ₹10,000. Flat nursing, pharmacy and flat diagnostics retain their supplied eligible amounts. That leaves **₹60,000 after ₹40,000 in room-linked deductions on a ₹1,00,000 bill**.

The report cites **PDF page 5** for the inpatient room-rent rule and **PDF page 32** for claims administration. Page 5 excludes diagnostics from the proration definition, while page 32 lists investigation expenses among charges that can vary with room category. The prototype routes the overlapping case to review. [Insurer policy wording](https://www.icicilombard.com/docs/default-source/default-document-library/icihlip23144v072223-icici-lombard-complete-health-insurance.pdf#page=5)

## How the demo works

| Step | What the prototype does |
|---|---|
| Verify the source | Check the local PDF against the registry and the fingerprint of the wording reviewed for the rule, then check the expected policy identifier and clauses on both cited pages. |
| Check claim inputs | Read the policy schedule reference, room entitlement and available cover, then the bill and tariff reference, daily room charge and itemized amounts already assessed as eligible. |
| Calculate and explain | Apply the direct cap to room and boarding. Apply the eligible-to-actual room-rate ratio to eligible charges that have a confirmed room-dependent tariff and are within the rule. Show billed, eligible, deducted and remaining amounts line by line. |

Start with the [demo guide](docs/icici-room-rent-demo.md) and the [synthetic sample bill](evals/icici_sample_claim.json). Review the [command-line entry point](scripts/icici_room_rent_demo.py), [room-rent calculation](src/agent/room_rent.py) and [test cases](evals/test_icici_room_rent.py) for implementation details.

## Future roadmap

1. **Add page-cited policy lookup.** Extract and search page-level text locally. Preserve document version, section, page and table context. Verify retrieval against known clauses before adding embeddings.
2. **Broaden reviewed claim rules.** Add multiple room rates, eligible room categories, procedure sub-limits, consumables, co-pays and deductibles one at a time. Confirm the wording, applicable schedule and endorsements before applying each rule. Add regression cases for each.
3. **Evaluate the workflow.** Grow the test cases into the planned 40-case benchmark for citation accuracy, exact arithmetic and decisions that need escalation. Measure end-to-end latency and test representative de-identified claim inputs before making reliability claims.
4. **Build the product interface.** Add an API and a lightweight interface once the verified workflow is repeatable. Evaluate hosting, monitoring and any optional language-model orchestration after measuring where they would help.
5. **Manage policy changes.** Detect changed documents and changed pages, validate a candidate version before making it available, and keep older versions so an audit uses the wording applicable to that claim.

## Portfolio positioning

For résumé, interview or LinkedIn use, describe the deliverable as a **local, citation-backed Python prototype for one real policy**. The sample outcome is synthetic. Other policy rules, automated bill reading, broader evaluation, cloud deployment and the under-20-second target are roadmap items. Actual insurer decisions and real-claim performance have yet to be validated.
