"""United MileagePlus deal evaluator (Streamlit UI). The maths lives in calc.py, the HTML pieces in ui.py."""

import streamlit as st

import calc
import ui
from calc import Settings, parse_amount
from ui import money

VERSION = "7.1"

st.set_page_config(page_title="United Deal Evaluator", page_icon="✈️", layout="centered")
st.html(ui.CSS)

EXAMPLES = {
    "acc": {"acc_miles": "4,500", "acc_pqp": "500", "acc_price": "199"},
    "ticket": {"t_cash": "450", "t_award": "25K", "t_taxes": "5.60"},
    "be": {"b_cash": "450"},
    "up": {"u_cash": "350", "u_miles": "20K", "u_copay": "75", "u_worth": "300"},
    "buy": {"m_price": "1,175", "m_miles": "50K", "m_bonus": "10K"},
}


def amount(label: str, key: str, placeholder: str = "", help: str | None = None, value: str = "") -> float:
    return parse_amount(st.text_input(label, value=value, key=key, placeholder=placeholder, help=help))


def fill_example(name: str) -> None:
    st.session_state.update(EXAMPLES[name])


def example_button(name: str) -> None:
    st.button("Try an example", key=f"ex_{name}", type="tertiary", icon=":material/bolt:",
              on_click=fill_example, args=(name,))


def show(html: str) -> None:
    st.html(html)


# --- Sidebar: one set of assumptions used by every tab ---------------------------

def sidebar() -> tuple[Settings, float, float]:
    with st.sidebar:
        st.header("Your assumptions")
        st.caption("Every tab uses these. Amounts accept shorthand like 25K or 1.2K.")

        mile_cents = st.number_input(
            "What a United mile is worth to you (¢)", min_value=0.3, max_value=5.0, value=1.3, step=0.05,
            help="Most valuations put United miles at 1.2–1.5¢. Use less if you rarely redeem well, "
                 "more if you book premium-cabin international awards.")

        st.subheader("United Club card")
        use_card = st.toggle("Pay with the United Club card", value=True)
        card_mult = st.number_input("Miles per $ on United purchases", min_value=1.0, max_value=10.0,
                                    value=float(calc.CLUB_CARD_MULTIPLIER), step=1.0, disabled=not use_card)
        card_pqp_per_15 = st.toggle("Card earns 1 PQP per $15 spent", value=True, disabled=not use_card,
                                    help=f"Up to {calc.CLUB_CARD_PQP_CAP:,} PQP a year.")

        st.subheader("Status")
        status = st.selectbox("Current Premier status", list(calc.FLIGHT_MILES_PER_DOLLAR),
                              help="Sets the award miles you earn per $ on cash tickets.")

        st.subheader("What PQP are worth to you")
        pqp_modes = {"Nothing: I'm not chasing status": "none", "A fixed $ per PQP": "fixed",
                     "A status goal": "goal"}
        pqp_mode = pqp_modes[st.radio("PQP valuation", list(pqp_modes), label_visibility="collapsed")]
        pqp_fixed = projected = target = tier_value = 0.0
        if pqp_mode == "fixed":
            pqp_fixed = st.number_input("$ per PQP", min_value=0.0, max_value=5.0, value=0.10, step=0.01,
                                        help="PQP only matter if they change your status. Few people should "
                                             "value a PQP above $0.25 unless it gets them over a threshold.")
        elif pqp_mode == "goal":
            tier = st.selectbox("Tier you're chasing", list(calc.PREMIER_THRESHOLDS), index=1)
            target = float(calc.PREMIER_THRESHOLDS[tier])
            projected = st.number_input("PQP you'll end the year with anyway", min_value=0, max_value=100_000,
                                        value=0, step=100)
            tier_value = st.number_input(f"What {tier} is worth to you ($)", min_value=0, max_value=20_000,
                                         value=500, step=50)
            st.caption(f"{tier} needs {target:,.0f} PQP (PQP-only route). The PQP from an offer are worth the "
                       "full amount above only if they push you over the line, and $0 otherwise.")

    s = Settings(
        mile_value=mile_cents / 100, use_card=use_card, card_multiplier=card_mult,
        card_pqp_per_dollar=calc.CLUB_CARD_PQP_PER_DOLLAR if (use_card and card_pqp_per_15) else 0.0,
        status=status, pqp_mode=pqp_mode, pqp_fixed_value=pqp_fixed, pqp_projected=float(projected),
        pqp_target=target, tier_value=float(tier_value),
    )
    return s, mile_cents, card_mult


def header(s: Settings, mile_cents: float, card_mult: float) -> None:
    pqp_chip = {"none": "PQP **not counted**", "fixed": f"PQP **${s.pqp_fixed_value:.2f}** each",
                "goal": f"PQP goal **{s.pqp_target:,.0f}**"}[s.pqp_mode]
    chips = [f"Mile **{mile_cents:.2f}¢**",
             f"Club card **{card_mult:g}x**" if s.use_card else "**No** United card",
             f"{s.status} · **{s.flight_rate:g}x** fares", pqp_chip]
    show(ui.hero("United Deal Evaluator",
                 "Is this United offer worth it? Every answer counts what your card and flights earn back. "
                 "Change the assumptions in the sidebar (» on a phone).", chips))


def ticket_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        o: calc.Option = r["option"]
        details = [("You pay", money(o.cash))]
        if o.miles_spent:
            details.append(("Miles spent", f"{o.miles_spent:,.0f}"))
        details += [("Miles earned", f"{o.miles_earned():,.0f}"), ("PQP earned", f"{o.pqp:,.0f}")]
        if r.get("cpm") is not None:
            details.append(("Value per mile", f"{r['cpm']:.2f}¢"))
        out.append({"name": o.name, "net": r["net_cost"], "details": details})
    return out


# --- Award Accelerator -----------------------------------------------------------------

def accelerator_tab(s: Settings, mile_cents: float) -> None:
    st.markdown("United offers these at checkout: extra award miles, sometimes with PQP "
                "(Premier Accelerator), for a fee.")
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            miles = amount("Miles offered", "acc_miles", "e.g. 4,500")
        with c2:
            pqp = amount("PQP offered", "acc_pqp", "0 if none")
        with c3:
            price = amount("Price ($)", "acc_price", "e.g. 199")
    if not (price or miles or pqp):
        show(ui.empty_state("Copy the offer from the united.com checkout page: the miles, any PQP, and the price."))
        example_button("acc")
        return
    r = calc.evaluate_accelerator(miles, pqp, price, s)
    if "error" in r:
        show(ui.empty_state(r["error"]))
        return
    stats = [("Value you get", money(r["value"]), f"{money(r['net'])} net")]
    if r["cpm_paid"] is not None:
        stats.append(("You pay per mile", f"{r['cpm_paid']:.2f}¢", f"you value them at {mile_cents:.2f}¢"))
    if r["breakeven_mile"] is not None:
        stats.append(("Break-even mile value", f"{r['breakeven_mile']:.2f}¢", "worth it above this"))
    show(ui.verdict_card(
        r["level"], r["label"],
        f"You pay {money(price)} and get back about {money(r['value'])}: {r['ratio'] * 100:.0f}¢ per $1.",
        stats, ui.pay_vs_get(price, r["value"], ui.ACCENTS[r["level"]]), r["reasons"]))
    with st.expander("How this was worked out"):
        st.markdown(f"""
| | |
|---|---|
| Accelerator miles | {miles:,.0f} |
| Club card miles on {money(price)} | {r['card_miles']:,.0f} |
| Miles total × {mile_cents:.2f}¢ | {money(r['miles_value'])} |
| PQP (offer {pqp:,.0f} + card {r['card_pqp']:,.0f}) | {r['total_pqp']:,.0f} → {money(r['pqp_value'])} |
| **Value** | **{money(r['value'])}** |
| Price | {money(price)} |
""")
        st.caption("Award Accelerator is charged by United, so it should earn the card's United rate. "
                   "Accelerator miles don't expire and post right away, but buy them only for an award "
                   "you'll actually book: unused miles earn nothing.")


# --- Ticket ---------------------------------------------------------------------------

def ticket_tab(s: Settings, mile_cents: float) -> None:
    st.markdown("Counts what each option earns back: card miles, flight miles and PQP on cash fares, and "
                "1 PQP per 100 miles on United-operated awards.")
    with st.container(border=True):  # one row per pair, so a phone stacks each pair together
        c1, c2 = st.columns(2)
        with c1:
            cash = amount("Cash price ($)", "t_cash", "e.g. 450")
        with c2:
            earn = amount("Base fare + carrier surcharges ($)", "t_earn", "optional",
                          help="The part of the cash fare that earns miles and PQP (shown on the fare "
                               "breakdown). Left blank, it's estimated as 85% of the cash price.")
        c1, c2 = st.columns(2)
        with c1:
            award = amount("Award price (miles)", "t_award", "e.g. 30K")
        with c2:
            taxes = amount("Award taxes & fees ($)", "t_taxes", "e.g. 5.60")
        c1, c2 = st.columns(2)
        with c1:
            mm_miles = amount("Money + Miles: miles", "t_mm_miles", "optional")
        with c2:
            mm_cash = amount("Money + Miles: cash ($)", "t_mm_cash", "optional")
    if not (cash and (award or mm_miles)):
        show(ui.empty_state("Enter the cash price and the award price for the same flight."))
        example_button("ticket")
        return
    r = calc.evaluate_ticket(cash, earn, award, taxes, mm_miles, mm_cash, s)
    if "error" in r:
        show(ui.empty_state(r["error"]))
        return
    best = r["best"]
    sub = f"Net cost {money(best['net_cost'])} after what it earns back."
    if r["award_cpm"] is not None:
        cpm = r["award_cpm"]
        sub += (f" The award gets **{cpm:.2f}¢ per mile** once taxes and lost earning are counted, "
                f"{'above' if cpm > mile_cents else 'below'} your {mile_cents:.2f}¢ "
                f"(the simple cash ÷ miles figure, {r['naive_cpm']:.2f}¢, overstates it).")
    show(ui.verdict_card("good", f"Book: {best['option'].name}", sub, kicker="Best option"))
    show(ui.option_cards(ticket_rows(r["rows"]), best["option"].name))
    notes = []
    if not earn:
        notes.append(f"Earning fare estimated at {money(r['earnable'])}. Enter the real base fare + surcharges "
                     "for a sharper answer.")
    notes.append("Money + Miles counts as a cash ticket with miles knocking money off: only the cash part earns.")
    st.caption(" ".join(notes))


# --- Break-even -----------------------------------------------------------------------

def breakeven_tab(s: Settings) -> None:
    mode = st.segmented_control("I know the…", ["Cash price", "Miles price"], default="Cash price",
                                key="be_mode") or "Cash price"
    with st.container(border=True):
        if mode == "Cash price":
            c1, c2, c3 = st.columns(3)
            with c1:
                b_cash = amount("Cash price ($)", "b_cash", "e.g. 450")
            with c2:
                b_earn = amount("Base fare + surcharges ($)", "b_earn", "optional")
            with c3:
                b_tax = amount("Award taxes ($)", "b_tax", value="5.60")
        else:
            c1, c2 = st.columns(2)
            with c1:
                b_miles = amount("Award price (miles)", "b_miles", "e.g. 30K")
            with c2:
                b_tax2 = amount("Award taxes ($)", "b_tax2", value="5.60")
    if mode == "Cash price":
        if not b_cash:
            show(ui.empty_state("Enter the cash fare to see the most miles worth spending instead."))
            example_button("be")
            return
        r = calc.max_miles_for_cash(b_cash, b_earn, b_tax, s)
        if "error" in r:
            show(ui.empty_state(r["error"]))
            return
        show(ui.big_number("Most miles worth spending", f"{r['max_miles']:,}",
                           f"If the award costs **fewer** than {r['max_miles']:,} miles, book the award. If it "
                           f"costs more, pay cash: the cash ticket's net cost is {money(r['cash_net'])} after "
                           "what it earns back."))
        return
    if not b_miles:
        show(ui.empty_state("Enter the award's miles price to see the cash fare it has to beat."))
        return
    r = calc.max_cash_for_miles(b_miles, b_tax2, s)
    if "error" in r:
        show(ui.empty_state(r["error"]))
        return
    show(ui.big_number("Break-even cash price", money(r["break_even_cash"]),
                       f"If the cash fare is **under** {money(r['break_even_cash'])}, pay cash and keep the miles. "
                       "Above it, the award is the better use."))


# --- Upgrade --------------------------------------------------------------------------

def upgrade_tab(s: Settings) -> None:
    st.markdown("Costs are what you pay on top of the ticket you already have.")
    with st.container(border=True):
        c1, c2 = st.columns(2)
        with c1:
            cash = amount("Cash upgrade price ($)", "u_cash", "e.g. 350")
        with c2:
            hours = st.number_input("Flight time (hours)", min_value=0.5, max_value=20.0, value=5.0, step=0.5)
        c1, c2 = st.columns(2)
        with c1:
            miles = amount("Upgrade with miles: miles", "u_miles", "optional")
        with c2:
            copay = amount("Upgrade with miles: co-pay ($)", "u_copay", "optional")
        c1, c2 = st.columns(2)
        with c1:
            fare = amount("Extra cost to buy the higher cabin outright ($)", "u_fare", "optional",
                          help="Higher-cabin fare minus what your current ticket cost.")
        with c2:
            worth = amount("What the better seat is worth to you ($)", "u_worth", "optional",
                           help="Your own number: what you'd happily pay for the bigger seat on this flight.")
        earns = st.checkbox("Paid upgrades earn flight miles and PQP", value=True,
                            help="United credits PQP and miles on purchased upgrades. Untick if your receipt "
                                 "says otherwise.")
    if not (cash or miles or fare):
        show(ui.empty_state("Enter at least one way to upgrade: cash, miles plus co-pay, or buying the cabin."))
        example_button("up")
        return
    r = calc.evaluate_upgrade(hours, cash, miles, copay, fare, worth, s, earns)
    if "error" in r:
        show(ui.empty_state(r["error"]))
        return
    level, text = r["verdict"]
    headline, _, sub = text.partition(": ")
    sub = sub[:1].upper() + sub[1:]
    best = r["best"]
    if best["per_hour"] is not None:
        sub += f" That's {money(best['per_hour'])} net per flight hour."
    show(ui.verdict_card(level, headline, sub, reasons=r["warnings"]))
    show(ui.option_cards(ticket_rows(r["rows"]), best["option"].name))


# --- Buy miles ------------------------------------------------------------------------

def buy_tab(s: Settings, mile_cents: float, card_mult: float) -> None:
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            price = amount("Price ($)", "m_price", "e.g. 1,175")
        with c2:
            miles = amount("Miles", "m_miles", "e.g. 50K")
        with c3:
            bonus = amount("Bonus miles", "m_bonus", "optional")
        coded = st.radio("How it codes on your card", [f"United purchase ({card_mult:g}x)", "Other purchase (1x)"],
                         horizontal=True, disabled=not s.use_card,
                         help="United's buy-miles page is run by Points.com, and the charge often codes as a "
                              "non-United purchase. Check a past statement.")
    united = coded.startswith("United")
    if not (price and (miles or bonus)):
        show(ui.empty_state("Enter the sale's price and miles from united.com/buymiles."))
        example_button("buy")
        return
    r = calc.evaluate_buy_miles(price, miles, bonus, s, united)
    if "error" in r:
        show(ui.empty_state(r["error"]))
        return
    stats = [("Sticker price", f"{r['cpm_sticker']:.2f}¢", "per mile"),
             ("After card earn-back", f"{r['cpm_net']:.2f}¢", f"you value them at {mile_cents:.2f}¢"),
             ("Card earns", f"{r['card_miles']:,.0f} mi", f"{r['card_pqp']:,.0f} PQP")]
    reasons = []
    if s.use_card:
        other = calc.evaluate_buy_miles(price, miles, bonus, s, not united)
        reasons.append(f"If it codes as {'1x' if united else f'{card_mult:g}x'} instead: "
                       f"{other['cpm_net']:.2f}¢ per mile ({other['label'].lower()}).")
    reasons.append("Buy miles only to top up for a specific award you've found. "
                   "Speculative purchases usually lose value.")
    show(ui.verdict_card(r["level"], r["label"], f"{r['total']:,.0f} miles for {money(price)}.", stats,
                         ui.pay_vs_get(price, r["value"], ui.ACCENTS[r["level"]]), reasons))


# --- Page -----------------------------------------------------------------------------

def about(card_mult: float) -> None:
    with st.expander("About and the rules it uses"):
        st.markdown(f"""
**How it decides:** each option becomes one *net cost*: cash paid, plus miles spent at your mile value,
minus what it earns back (Club card miles and PQP, flight miles and PQP on cash fares). Lowest wins.

**MileagePlus rules it uses (2026):** cash fares earn {', '.join(f'{k.replace("Premier ", "")} {v}x' for k, v in calc.FLIGHT_MILES_PER_DOLLAR.items())}
on base fare + surcharges (cap {calc.FLIGHT_MILES_CAP:,}), and 1 PQP per $1 of it. United-operated awards earn 1 PQP per
100 miles. The Club card earns {card_mult:g}x on United and 1 PQP per $15 (cap {calc.CLUB_CARD_PQP_CAP:,}/yr).
PQP-only status lines: {', '.join(f'{k.replace("Premier ", "")} {v:,}' for k, v in calc.PREMIER_THRESHOLDS.items())}.
""")
    show(ui.footnote(f"Version {VERSION}. For information only: check prices and rules on united.com before you buy."))


def main() -> None:
    s, mile_cents, card_mult = sidebar()
    header(s, mile_cents, card_mult)
    tabs = st.tabs([":material/workspace_premium: Award Accelerator", ":material/airplane_ticket: Ticket",
                    ":material/balance: Break-even", ":material/airline_seat_recline_extra: Upgrade",
                    ":material/payments: Buy miles"])
    with tabs[0]:
        accelerator_tab(s, mile_cents)
    with tabs[1]:
        ticket_tab(s, mile_cents)
    with tabs[2]:
        breakeven_tab(s)
    with tabs[3]:
        upgrade_tab(s)
    with tabs[4]:
        buy_tab(s, mile_cents, card_mult)
    about(card_mult)


main()
