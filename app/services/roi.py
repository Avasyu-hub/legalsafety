"""Legal ROI Calculator: is it worth pursuing, and by which route? Planning estimates, not quotes."""
from __future__ import annotations

# Civil court fee range as % of the claim. Broad planning ranges; states revise them often.
COURT_FEE = {"Delhi": (1, 3), "Karnataka": (1.5, 4), "Maharashtra": (1, 5), "Tamil Nadu": (1, 3.5), "Uttar Pradesh": (1.5, 4), "Gujarat": (1, 3), "West Bengal": (1.5, 4.5)}
DEFAULT_FEE = (1, 7.5)
HEARINGS = {"simple": 10, "moderate": 18, "complex": 30}
CONSUMER_FEES = ((500_000, 0), (1_000_000, 200), (2_000_000, 400), (5_000_000, 1000), (10_000_000, 2000), (20_000_000, 2500),
                 (40_000_000, 3000), (60_000_000, 4000), (80_000_000, 5000), (100_000_000, 6000), (float("inf"), 7500))
# Which routes make sense for which dispute
FITS = {
    "consumer": ("negotiate", "consumer", "lok_adalat", "civil"), "tenancy": ("negotiate", "rent", "lok_adalat", "civil"),
    "employment": ("negotiate", "labour", "lok_adalat", "civil"), "money_recovery": ("negotiate", "msme", "lok_adalat", "civil"),
    "cheque_bounce": ("negotiate", "s138", "lok_adalat", "civil"), "property": ("negotiate", "rera", "lok_adalat", "civil"),
    "other": ("negotiate", "lok_adalat", "civil")}


def consumer_fee(value: float) -> int:
    return next(fee for cap, fee in CONSUMER_FEES if value <= cap)


def calculate(category: str, amount: float, state: str, evidence: str, complexity: str, hearing_fee: float, use_advocate: bool, daily_income: float) -> dict:
    hearings = HEARINGS[complexity]
    low, high = COURT_FEE.get(state, DEFAULT_FEE)
    lawyer = hearing_fee if use_advocate else 0
    # name, fixed cost (low, high), hearings attended, months (low, high), settles/recovers share when evidence is strong
    table = {
        "negotiate": ("Demand notice and settlement", (100, 500), 0, (1, 2), .45, "Cheap and quick. Depends on the other side being willing."),
        "lok_adalat": ("Lok Adalat", (0, 500), 2, (1, 4), .55, "No court fee. Works only if both sides agree."),
        "consumer": ("District Consumer Commission", (consumer_fee(amount), consumer_fee(amount) + 1500), max(4, hearings // 3), (6, 18), .75, "You can argue your own case. File online through e-Jagriti."),
        "rent": ("Rent Authority or Rent Controller", (500, 3000), max(4, hearings // 3), (3, 12), .7, "Low fees. Availability depends on your state's rent law."),
        "labour": ("Labour Commissioner or wage authority", (0, 500), max(3, hearings // 4), (2, 9), .7, "Free to file. Compensation can be added to unpaid wages."),
        "msme": ("MSME Samadhaan", (0, 1000), 4, (4, 12), .7, "Only if you are Udyam registered. Compound interest applies."),
        "s138": ("Cheque bounce complaint (s.138)", (1000, 5000), hearings, (8, 24), .75, "Strong pressure to pay. Strict time limits."),
        "rera": ("State RERA authority", (1000, 5000), max(4, hearings // 3), (4, 12), .7, "For disputes with builders and agents."),
        "civil": ("Civil Court", (amount * low / 100, amount * high / 100), hearings, (24, 48), .7, "Most powerful, slowest and most expensive."),
    }
    strength = {"strong": 1.0, "some": .7, "little": .4}[evidence]
    rows = []
    for key in FITS.get(category, FITS["other"]):
        name, fixed, visits, months, share, note = table[key]
        factor = 1 if key in ("civil", "s138") else .5  # simpler forums need less advocate time
        fees = lawyer * visits * factor
        time_cost = daily_income * visits
        cost_low, cost_high = round(fixed[0] + fees * .8 + time_cost), round(fixed[1] + fees * 1.2 + time_cost)
        expected = amount * share * strength
        net = round(expected - (cost_low + cost_high) / 2)
        verdict = "good" if net > amount * .25 else "maybe" if net > 0 else "poor"
        rows.append({"id": key, "name": name, "cost": [cost_low, cost_high], "months": list(months), "visits": visits, "likely_recovery": round(expected), "net": net, "verdict": verdict, "note": note})
    rows.sort(key=lambda r: (-r["net"], r["months"][0]))
    best = rows[0]
    worth = best["net"] > 0
    return {"routes": rows, "worth_it": worth, "best": best["id"],
            "headline": f"Start with: {best['name']}" if worth else "The likely cost is more than the likely recovery",
            "assumptions": [f"Likely recovery is an assumption: a share of the claim, reduced for {'little' if evidence == 'little' else evidence} evidence. It is not a prediction.",
                            f"Civil court fee of {low:g}% to {high:g}% of the claim. Check your state's current Court Fees Act.",
                            f"{hearings} hearings for a {complexity} civil case" + (f", at ₹{hearing_fee:,.0f} per hearing." if use_advocate else ", without an advocate."),
                            "Free legal aid can bring advocate costs to zero. Call 15100."]}
