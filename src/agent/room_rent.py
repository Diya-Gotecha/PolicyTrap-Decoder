"""Local estimate for the reviewed ICICI inpatient room-rent clause."""

from dataclasses import dataclass
from decimal import Decimal
import re


UIN = "ICIHLIP23144V072223"
ROOM_DEPENDENT = {"nursing", "operation_theatre", "practitioner"}
EXEMPT = {"icu", "pharmacy", "consumables", "implants", "medical_devices"}


class ReviewNeeded(ValueError):
    """The evidence is missing or outside the supported calculation."""


@dataclass(frozen=True)
class Line:
    label: str
    billed: int
    eligible_before_room_rent: int
    after_room_rent: int
    reason: str

    @property
    def room_deduction(self):
        return self.eligible_before_room_rent - self.after_room_rent


@dataclass(frozen=True)
class Estimate:
    actual_rate: int
    entitled_rate: int
    schedule_reference: str
    billing_reference: str
    lines: list[Line]
    cover_limit: int

    @property
    def subtotal(self):
        return sum(line.after_room_rent for line in self.lines)

    @property
    def payout(self):
        return min(self.subtotal, self.cover_limit)


def money(value, label, *, positive=False):
    """Read rupees as exact integer paise."""
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", str(value)):
        raise ReviewNeeded(f"Enter {label} as a nonnegative INR amount with up to two decimals.")
    paise = int(Decimal(str(value)) * 100)
    if positive and paise == 0:
        raise ReviewNeeded(f"Enter a positive amount for {label}.")
    return paise


def required_reference(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ReviewNeeded(f"Enter a reference for {label}.")
    return value.strip()


def estimate_room_rent(case):
    if not isinstance(case, dict):
        raise ReviewNeeded("Provide a JSON object with the policy schedule and hospital bill.")
    schedule = case.get("policy_schedule")
    if not isinstance(schedule, dict) or schedule.get("uin") != UIN:
        raise ReviewNeeded(f"Provide the applicable policy schedule for UIN {UIN}.")
    schedule_reference = required_reference(schedule.get("reference"), "the applicable policy schedule")
    entitled = money(schedule.get("eligible_room_rate_inr"), "the eligible daily room rate", positive=True)
    cover = money(schedule.get("available_inpatient_cover_inr"), "the available inpatient cover")

    bill = case.get("hospital_bill")
    if not isinstance(bill, dict):
        raise ReviewNeeded("Provide the itemized hospital bill.")
    billing_reference = required_reference(bill.get("reference"), "the hospital bill and tariff evidence")
    actual = money(bill.get("actual_room_rate_inr"), "the actual daily room rate", positive=True)
    days = bill.get("room_days")
    if type(days) is not int or days < 1:
        raise ReviewNeeded("Enter a positive whole number of days at the stated room rate.")
    items = bill.get("items")
    if not isinstance(items, list):
        raise ReviewNeeded("Provide an item list for charges other than room and boarding.")

    lines = [Line("Room and boarding", actual * days, actual * days, min(actual, entitled) * days,
                  "Daily room cap" if actual > entitled else "Within daily room cap")]
    for item in items:
        if not isinstance(item, dict):
            raise ReviewNeeded("Each bill item must contain a description, category and amounts.")
        label = required_reference(item.get("description"), "a bill item description")
        category = item.get("category")
        if not isinstance(category, str) or category not in ROOM_DEPENDENT | EXEMPT | {"diagnostics"}:
            raise ReviewNeeded(f"{label}: confirm its bill category before estimating.")
        billed = money(item.get("billed_inr"), f"{label} billed amount")
        eligible = money(item.get("eligible_before_room_rent_inr"), f"{label} amount eligible before room rent")
        if eligible > billed:
            raise ReviewNeeded(f"{label}: the eligible amount exceeds the billed amount.")
        after = eligible
        if eligible == 0:
            reason = "No eligible charge supplied"
        elif category in EXEMPT:
            reason = "Exempt from room-linked proration"
        elif actual <= entitled:
            reason = "Within daily room cap"
        else:
            varies = item.get("varies_by_room_category")
            if type(varies) is not bool:
                raise ReviewNeeded(f"{label}: confirm in the hospital tariffs whether the charge varies by room.")
            if not varies:
                reason = "Flat tariff across room categories"
            elif category == "diagnostics":
                raise ReviewNeeded(f"{label}: room-based diagnostics need review. PDF pages 5 and 32 differ.")
            else:
                after, remainder = divmod(eligible * entitled, actual)
                after += int(2 * remainder >= actual)
                reason = "Room-based tariff, prorated"
        lines.append(Line(label, billed, eligible, after, reason))

    return Estimate(actual, entitled, schedule_reference, billing_reference, lines, cover)
