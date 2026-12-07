"""All inputs are exact integer paise, except the whole-day count.

The web build compiles this function to JavaScript with PScript.
"""


def compare_deduction(allowance, charged, days, deducted):
    PSCRIPT_OVERLOAD = False  # Numeric inputs only. Emit native integer-safe arithmetic.
    daily_gap = max(0, charged - allowance)
    room_gap = daily_gap * days
    overlap = min(room_gap, deducted)
    return [daily_gap, room_gap, overlap, deducted - overlap]
