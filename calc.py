"""Pure calculation layer for the United deal evaluator.

Everything here is plain Python with no Streamlit, so it can be unit tested.

The model: every option is reduced to one number, its *net cost* in dollars:

    net cost = cash paid
             + miles spent   x your mile value
             - miles earned  x your mile value      (Club card + flight earning)
             - PQP earned    x what PQP are worth to you

The cheapest net cost wins. A deal (Award Accelerator, buying miles) is worth it
when what you get back is worth more than what you pay.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# --- MileagePlus facts (2026). Kept here so they are easy to update. ---------

# Award miles per dollar of base fare + carrier-imposed surcharges, by status.
FLIGHT_MILES_PER_DOLLAR = {
    "General member": 5,
    "Premier Silver": 7,
    "Premier Gold": 8,
    "Premier Platinum": 9,
    "Premier 1K": 11,
}
FLIGHT_MILES_CAP = 75_000  # most award miles one ticket can earn

# PQP-only thresholds for the 2026 qualifying year (PQP + PQF routes are lower).
PREMIER_THRESHOLDS = {
    "Premier Silver": 6_000,
    "Premier Gold": 12_000,
    "Premier Platinum": 18_000,
    "Premier 1K": 28_000,
}

AWARD_PQP_PER_MILE = 1 / 100  # United-operated award flights: 1 PQP per 100 miles redeemed

# United Club card defaults: 5x on United purchases, 1 PQP per $15 on all spend.
CLUB_CARD_MULTIPLIER = 5
CLUB_CARD_PQP_PER_DOLLAR = 1 / 15
CLUB_CARD_PQP_CAP = 28_000  # per calendar year; not enforced, shown as a note


@dataclass
class Settings:
    mile_value: float = 0.013            # dollars per mile (1.3 cents)
    use_card: bool = True                 # paying with the United Club card
    card_multiplier: float = CLUB_CARD_MULTIPLIER
    card_pqp_per_dollar: float = CLUB_CARD_PQP_PER_DOLLAR
    status: str = "General member"
    # How PQP are valued: "none" (worth $0), "fixed" ($ per PQP) or "goal"
    # (worth tier_value only if they push you over a Premier threshold).
    pqp_mode: str = "none"
    pqp_fixed_value: float = 0.0
    pqp_projected: float = 0.0           # PQP you expect to finish the year with anyway
    pqp_target: float = 0.0              # threshold you're chasing
    tier_value: float = 0.0              # what reaching it is worth to you, in dollars

    @property
    def flight_rate(self) -> float:
        return FLIGHT_MILES_PER_DOLLAR.get(self.status, 5)


# --- Building blocks ---------------------------------------------------------

def parse_amount(text) -> float:
    """Parse '13.6K', '$1,200', '1.2m', '500' and so on. Bad or empty input is 0."""
    if text is None:
        return 0.0
    s = str(text).strip().upper().replace(",", "").replace("$", "").replace("¢", "")
    if not s:
        return 0.0
    mult = 1.0
    if s.endswith("K"):
        mult, s = 1_000.0, s[:-1]
    elif s.endswith("M"):
        mult, s = 1_000_000.0, s[:-1]
    try:
        value = float(s) * mult
    except ValueError:
        return 0.0
    return value if value >= 0 else 0.0


def card_earn(spend: float, s: Settings, united_purchase: bool = True) -> tuple[float, float]:
    """(miles, PQP) the card earns on `spend`. Non-United purchases earn 1x."""
    if not s.use_card or spend <= 0:
        return 0.0, 0.0
    rate = s.card_multiplier if united_purchase else 1.0
    return spend * rate, spend * s.card_pqp_per_dollar


def pqp_value(pqp: float, s: Settings) -> float:
    """Dollar value of earning `pqp` extra PQP, under the chosen PQP mode."""
    if pqp <= 0:
        return 0.0
    if s.pqp_mode == "fixed":
        return pqp * s.pqp_fixed_value
    if s.pqp_mode == "goal":
        before = s.pqp_projected
        after = before + pqp
        if s.pqp_target > 0 and before < s.pqp_target <= after:
            return s.tier_value
        return 0.0
    return 0.0


def pqp_goal_note(pqp: float, s: Settings) -> str | None:
    """Plain-English note about a status goal, or None if no goal is set."""
    if s.pqp_mode != "goal" or s.pqp_target <= 0:
        return None
    before = s.pqp_projected
    after = before + pqp
    if before >= s.pqp_target:
        return f"You already reach {s.pqp_target:,.0f} PQP without this, so its PQP add nothing toward the goal."
    if after >= s.pqp_target:
        return f"This gets you from {before:,.0f} to {after:,.0f} PQP, over the {s.pqp_target:,.0f} threshold."
    return (f"This only gets you to {after:,.0f} of {s.pqp_target:,.0f} PQP "
            f"({s.pqp_target - after:,.0f} short), so its PQP are worth $0 unless you close the gap some other way.")


@dataclass
class Option:
    """One way of paying, reduced to its net cost."""
    name: str
    cash: float = 0.0
    miles_spent: float = 0.0
    card_miles: float = 0.0
    flight_miles: float = 0.0
    pqp: float = 0.0
    available: bool = True
    notes: list[str] = field(default_factory=list)

    def miles_earned(self) -> float:
        return self.card_miles + self.flight_miles

    def earn_back(self, s: Settings) -> float:
        """Dollar value of everything this option earns back."""
        return self.miles_earned() * s.mile_value + pqp_value(self.pqp, s)

    def net_cost(self, s: Settings) -> float:
        return self.cash + self.miles_spent * s.mile_value - self.earn_back(s)

    def net_cash_cost(self, s: Settings) -> float:
        """Net cost leaving out the miles spent: what the option costs in money terms."""
        return self.cash - self.earn_back(s)


# --- Ticket: cash vs award vs Money + Miles ---------------------------------

def default_earnable(cash_price: float) -> float:
    """Rough base fare + carrier surcharges when the user doesn't know it (taxes ~15%)."""
    return round(cash_price * 0.85, 2)


def cash_option(cash_price: float, earnable: float, s: Settings) -> Option:
    cm, cpqp = card_earn(cash_price, s)
    flight = min(earnable * s.flight_rate, FLIGHT_MILES_CAP)
    return Option("Cash", cash=cash_price, card_miles=cm, flight_miles=flight, pqp=earnable + cpqp)


def award_option(miles: float, taxes: float, s: Settings) -> Option:
    cm, cpqp = card_earn(taxes, s)
    return Option("Miles (award)", cash=taxes, miles_spent=miles, card_miles=cm,
                  pqp=miles * AWARD_PQP_PER_MILE + cpqp, available=miles > 0)


def money_miles_option(miles: float, cash: float, cash_price: float, earnable: float, s: Settings) -> Option:
    """United Money + Miles: miles pay part of a cash fare; the cash part earns."""
    cm, cpqp = card_earn(cash, s)
    taxes_in_fare = max(cash_price - earnable, 0.0)
    earning_cash = max(cash - taxes_in_fare, 0.0)
    flight = min(earning_cash * s.flight_rate, FLIGHT_MILES_CAP)
    return Option("Money + Miles", cash=cash, miles_spent=miles, card_miles=cm, flight_miles=flight,
                  pqp=earning_cash + cpqp, available=miles > 0 and cash > 0)


def cents_per_mile(option: Option, cash: Option, s: Settings) -> float | None:
    """True redemption value: money saved versus paying cash, per mile spent (in cents).

    Unlike the usual cash-price / miles, this subtracts the award's taxes and the
    miles and PQP the cash ticket would have earned.
    """
    if option.miles_spent <= 0:
        return None
    saved = cash.net_cash_cost(s) - option.net_cash_cost(s)
    return saved / option.miles_spent * 100


def evaluate_ticket(cash_price: float, earnable: float | None, award_miles: float, award_taxes: float,
                    mm_miles: float, mm_cash: float, s: Settings) -> dict:
    if cash_price <= 0:
        return {"error": "Enter the cash price of the ticket."}
    if award_miles <= 0 and mm_miles <= 0:
        return {"error": "Enter the miles price for the award or Money + Miles option."}
    if not earnable or earnable <= 0:
        earnable = default_earnable(cash_price)
    earnable = min(earnable, cash_price)

    options = [cash_option(cash_price, earnable, s)]
    if award_miles > 0:
        options.append(award_option(award_miles, award_taxes, s))
    if mm_miles > 0 and mm_cash > 0:
        options.append(money_miles_option(mm_miles, mm_cash, cash_price, earnable, s))

    cash = options[0]
    rows = []
    for o in options:
        rows.append({"option": o, "net_cost": o.net_cost(s), "cpm": cents_per_mile(o, cash, s)})
    best = min(rows, key=lambda r: r["net_cost"])

    award_row = next((r for r in rows if r["option"].name == "Miles (award)"), None)
    naive_cpm = (cash_price - award_taxes) / award_miles * 100 if award_miles > 0 else None
    return {"rows": rows, "best": best, "earnable": earnable, "naive_cpm": naive_cpm,
            "award_cpm": award_row["cpm"] if award_row else None}


# --- Break-even ---------------------------------------------------------------

def max_miles_for_cash(cash_price: float, earnable: float | None, taxes: float, s: Settings) -> dict:
    """Most miles worth spending on an award instead of paying `cash_price`."""
    if cash_price <= 0:
        return {"error": "Enter the cash price."}
    if not earnable or earnable <= 0:
        earnable = default_earnable(cash_price)
    target = cash_option(cash_price, min(earnable, cash_price), s).net_cost(s)
    if award_option(0, taxes, s).net_cost(s) > target:
        return {"max_miles": 0, "cash_net": target, "earnable": earnable}
    # Walk up in 100-mile steps. Works with the non-linear status-goal mode too.
    m = 0
    while m < 5_000_000 and award_option(m + 100, taxes, s).net_cost(s) <= target:
        m += 100
    return {"max_miles": m, "cash_net": target, "earnable": earnable}


def max_cash_for_miles(miles: float, taxes: float, s: Settings, earnable_ratio: float = 0.85) -> dict:
    """Cash price at which paying cash becomes as good as spending `miles` on the award."""
    if miles <= 0:
        return {"error": "Enter the miles price."}
    award_net = award_option(miles, taxes, s).net_cost(s)
    price = 0.0
    while price < 200_000:
        if cash_option(price, price * earnable_ratio, s).net_cost(s) >= award_net:
            break
        price += 1
    return {"break_even_cash": price, "award_net": award_net}


# --- Award Accelerator ----------------------------------------------------------

def verdict_from_ratio(ratio: float) -> tuple[str, str]:
    """Map value-returned / price-paid to (level, label)."""
    if ratio >= 1.15:
        return "good", "Good deal"
    if ratio >= 1.0:
        return "fair", "Roughly break-even"
    if ratio >= 0.85:
        return "poor", "Slightly overpriced"
    return "bad", "Not worth it"


def evaluate_accelerator(miles: float, pqp: float, price: float, s: Settings) -> dict:
    if price <= 0:
        return {"error": "Enter what United is charging for the offer."}
    if miles <= 0 and pqp <= 0:
        return {"error": "Enter the miles and/or PQP the offer gives you."}

    card_miles, card_pqp = card_earn(price, s)
    total_pqp = pqp + card_pqp
    miles_value = (miles + card_miles) * s.mile_value
    pqp_val = pqp_value(total_pqp, s)
    value = miles_value + pqp_val
    ratio = value / price
    level, label = verdict_from_ratio(ratio)

    cost_after_card = price - card_miles * s.mile_value
    cpm_paid = cost_after_card / miles * 100 if miles > 0 else None
    # PQP value at which the offer breaks even (per PQP), given your mile value.
    breakeven_pqp = (cost_after_card - miles * s.mile_value) / total_pqp if total_pqp > 0 else None
    # Mile value at which the offer breaks even, given your PQP value.
    breakeven_mile = (price - pqp_val) / (miles + card_miles) * 100 if miles + card_miles > 0 else None

    reasons = []
    if cpm_paid is not None:
        reasons.append(
            f"After the card's earn-back you pay {cpm_paid:.2f}¢ for each Accelerator mile; "
            f"you value miles at {s.mile_value * 100:.2f}¢.")
    if pqp > 0 and s.pqp_mode == "none":
        reasons.append("You've told the calculator PQP are worth nothing to you, so the PQP add no value. "
                       "Set a PQP value or a status goal in the sidebar if you're chasing status.")
    if breakeven_pqp is not None and pqp > 0:
        if breakeven_pqp <= 0:
            reasons.append("The miles alone are worth the price; the PQP are a free bonus.")
        else:
            reasons.append(f"It only pays off if a PQP is worth at least ${breakeven_pqp:.2f} to you.")
    goal = pqp_goal_note(total_pqp, s)
    if goal:
        reasons.append(goal)

    return {
        "card_miles": card_miles, "card_pqp": card_pqp, "total_pqp": total_pqp,
        "miles_value": miles_value, "pqp_value": pqp_val, "value": value,
        "net": value - price, "ratio": ratio, "level": level, "label": label,
        "cpm_paid": cpm_paid, "breakeven_pqp": breakeven_pqp, "breakeven_mile": breakeven_mile,
        "reasons": reasons,
    }


# --- Buy miles -------------------------------------------------------------------

def evaluate_buy_miles(price: float, miles: float, bonus: float, s: Settings, united_purchase: bool = True) -> dict:
    total = miles + bonus
    if price <= 0 or total <= 0:
        return {"error": "Enter the price and the miles."}
    card_miles, card_pqp = card_earn(price, s, united_purchase)
    pqp_val = pqp_value(card_pqp, s)
    net_cost = price - card_miles * s.mile_value - pqp_val
    cpm_net = net_cost / total * 100
    cpm_sticker = price / total * 100
    value = (total + card_miles) * s.mile_value + pqp_val
    level, label = verdict_from_ratio(value / price)
    return {"total": total, "card_miles": card_miles, "card_pqp": card_pqp, "net_cost": net_cost,
            "cpm_net": cpm_net, "cpm_sticker": cpm_sticker, "value": value, "net": value - price,
            "level": level, "label": label}


# --- Upgrades ----------------------------------------------------------------------

def evaluate_upgrade(hours: float, cash_upgrade: float, upgrade_miles: float, copay: float,
                     fare_difference: float, worth_to_you: float, s: Settings,
                     paid_upgrade_earns: bool = True) -> dict:
    """Compare ways to sit in the better cabin, each as a net cost on top of what you paid."""
    options: list[Option] = []
    if cash_upgrade > 0:
        cm, cpqp = card_earn(cash_upgrade, s)
        flight = cash_upgrade * s.flight_rate if paid_upgrade_earns else 0.0
        pqp = (cash_upgrade if paid_upgrade_earns else 0.0) + cpqp
        options.append(Option("Cash upgrade", cash=cash_upgrade, card_miles=cm, flight_miles=flight, pqp=pqp))
    if upgrade_miles > 0:
        cm, cpqp = card_earn(copay, s)
        options.append(Option("Miles + co-pay upgrade", cash=copay, miles_spent=upgrade_miles,
                              card_miles=cm, pqp=cpqp))
    if fare_difference > 0:
        cm, cpqp = card_earn(fare_difference, s)
        earnable = default_earnable(fare_difference)
        options.append(Option("Buy the higher cabin outright", cash=fare_difference, card_miles=cm,
                              flight_miles=earnable * s.flight_rate, pqp=earnable + cpqp))
    if not options:
        return {"error": "Enter at least one upgrade price."}

    rows = [{"option": o, "net_cost": o.net_cost(s),
             "per_hour": o.net_cost(s) / hours if hours > 0 else None} for o in options]
    best = min(rows, key=lambda r: r["net_cost"])

    warnings = []
    if hours and hours < 3:
        warnings.append(f"A {hours:g}-hour flight is short; a better seat buys you little time in it.")
    if worth_to_you > 0:
        if best["net_cost"] > worth_to_you:
            verdict = ("bad", f"Skip it: the cheapest way costs ${best['net_cost']:,.0f} net, "
                              f"more than the ${worth_to_you:,.0f} it's worth to you.")
        else:
            verdict = ("good", f"Worth it: {best['option'].name} at ${best['net_cost']:,.0f} net, "
                               f"under the ${worth_to_you:,.0f} it's worth to you.")
    else:
        verdict = ("fair", f"Cheapest way: {best['option'].name} at ${best['net_cost']:,.0f} net. "
                           "Enter what the upgrade is worth to you for a yes/no answer.")
    for r in rows:
        o = r["option"]
        if o.miles_spent > 0 and r["net_cost"] > 0:
            cash_rows = [x for x in rows if x["option"].miles_spent == 0]
            if cash_rows:
                cheapest_cash = min(x["option"].net_cash_cost(s) for x in cash_rows)
                cpm = (cheapest_cash - o.net_cash_cost(s)) / o.miles_spent * 100
                r["cpm"] = cpm
    return {"rows": rows, "best": best, "verdict": verdict, "warnings": warnings}
