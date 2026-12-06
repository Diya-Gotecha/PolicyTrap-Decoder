# ICICI inpatient room-rent demo

The demo runs locally using Python and the actual ICICI Lombard Complete Health Insurance wording, UIN `ICIHLIP23144V072223`. It verifies the local PDF against the registry and checks the relevant sections before calculating. The example policy schedule and hospital bill are synthetic.

## Run the example

From the project folder with Python 3.11 or later:

```powershell
python -m pip install pypdf
python scripts/icici_room_rent_demo.py
python -m unittest discover -s evals -v
```

The demo uses the registered copy at `data/raw_pdfs/icici_complete_health.pdf`. If that file is missing, follow the PDF download instructions in the [README](../README.md#7-quickstart-current-stage-scaffolding--pdf-diagnostics).

The sample has a ₹100,000 hospital bill. The daily room rate is ₹10,000 over two days, and the supplied schedule allows ₹5,000 per day. The demo deducts ₹10,000 from room and boarding and ₹30,000 from the two room-dependent services. The sample payout estimate is ₹60,000. The flat nursing tariff, pharmacy, and flat diagnostics keep their supplied eligible amounts.

## Run with a different bill

Copy [the sample JSON](../evals/icici_sample_claim.json) to a private location and pass its path:

```powershell
python scripts/icici_room_rent_demo.py "C:\path\to\claim.json"
```

- From the policy schedule and any applicable endorsement, confirm the UIN and record the daily room allowance for this admission. For a room-category entitlement, use the hospital's documented rate for that category. Record the available inpatient cover and identify the source without personal identifiers.
- From the itemized bill, enter the daily room-and-boarding rate, the number of whole days at that rate, and each additional charge. Use one non-ICU room rate for this demo. Use neutral descriptions and a private source reference. Supported categories are `nursing`, `operation_theatre`, `practitioner` (fees within the admitting hospital), `icu`, `pharmacy`, `consumables`, `implants`, `medical_devices`, and `diagnostics`.
- For each charge, enter its billed amount and the amount already deemed eligible before room-rent proration. Enter `varies_by_room_category` based on hospital tariffs. Provide the billed total including any taxes attributable to that line. The example inputs use decimal strings for exact amounts.
- If the applicable schedule or tariff information is unavailable, obtain it first. Room-dependent diagnostics require review because page 5 excludes diagnostics from proration while page 32 lists investigation expenses among room-dependent charges. The demo stops without an estimate in that case.

## Scope of the estimate

Page 5 of the PDF covers the inpatient room-rent cap, proportionate reduction, and exceptions. Page 32 covers claims administration and lists other adjustments. The demo caps the room line at the supplied entitlement, prorates covered room-dependent lines by eligible daily rate divided by actual daily rate, and caps the resulting subtotal at the supplied available inpatient cover. The report links to both pages of the actual local PDF. Each prorated line rounds half up to the nearest paise.

The estimate assumes the ordinary room charge is otherwise eligible and relies on pre-reviewed charge eligibility and cover. Coverage exclusions, co-pays, deductibles, procedure sub-limits, multiple room rates, and insurer adjudication require separate review. The demo accepts structured JSON. Transcribe inputs from supporting documents locally and keep real bills and schedules outside Git.

## Open the browser guide

Open **Policy guide.html** in the project folder. The English guide matches a question to reviewed explanations using inverse document frequency weights across six topics. Click a source to open the verified local policy PDF. The room price selector explores four fictional bills computed by the existing Python calculator. Questions and scenarios stay in the browser. The wording and schedule apply only to the reviewed ICICI inpatient example.

To rebuild the guide after restoring the policy PDF, install pypdf and run `python scripts/build_policy_guide.py` from the project folder. Building checks the policy fingerprint and cited clauses. Keep the PDF at its registered relative path for offline citations.