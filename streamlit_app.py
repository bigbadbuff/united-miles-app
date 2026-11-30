"""United MileagePlus deal evaluator (Streamlit UI). The maths lives in calc.py."""

import pandas as pd
import streamlit as st

import calc
from calc import Settings, parse_amount

VERSION = "7.0"

st.set_page_config(page_title="United Deal Evaluator", page_icon="✈️", layout="centered")

LEVEL_BOX = {"good": st.success, "fair": st.info, "poor": st.warning, "bad": st.error}


def money(x: float) -> str:
    return f"-${-x:,.2f}" if x < 0 else f"${x:,.2f}"


def amount(label: str, key: str, placeholder: str = "", help: str | None = None, value: str = "") -> float:
    return parse_amount(st.text_input(label, value=value, key=key, placeholder=placeholder, help=help))


# --- Sidebar: one set of assumptions used by every tab ---------------------------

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
    PQP_MODES = {"Nothing: I'm not chasing status": "none", "A fixed $ per PQP": "fixed",
                 "A status goal": "goal"}
    pqp_mode = PQP_MODES[st.radio("PQP valuation", list(PQP_MODES), label_visibility="collapsed")]
    pqp_fixed = projected = target = tier_value = 0.0
    if pqp_mode == "fixed":
        pqp_fixed = st.number_input("$ per PQP", min_value=0.0, max_value=5.0, value=0.10, step=0.01,
                                    help="PQP only matter if they change your status. Few people should value "
                                         "a PQP above $0.25 unless it gets them over a threshold.")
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
    mile_value=mile_cents / 100,
    use_card=use_card,
    card_multiplier=card_mult,
    card_pqp_per_dollar=calc.CLUB_CARD_PQP_PER_DOLLAR if (use_card and card_pqp_per_15) else 0.0,
    status=status,
    pqp_mode=pqp_mode,
    pqp_fixed_value=pqp_fixed,
    pqp_projected=float(projected),
    pqp_target=target,
    tier_value=float(tier_value),
)

st.title("United Deal Evaluator ✈️")
card_txt = f"Club card {card_mult:g}x" if use_card else "no United card"
st.caption(f"Miles at **{mile_cents:.2f}¢** · {card_txt} · {status} "
           f"({s.flight_rate}x on cash fares) · change these in the sidebar")


def options_table(rows: list[dict]) -> None:
    data = []
    for r in rows:
        o: calc.Option = r["option"]
        data.append({
            "Option": o.name,
            "You pay": money(o.cash),
            "Miles spent": f"{o.miles_spent:,.0f}",
            "Miles earned": f"{o.miles_earned():,.0f}",
            "PQP earned": f"{o.pqp:,.0f}",
            "Net cost": money(r["net_cost"]),
            "¢ per mile": f"{r['cpm']:.2f}¢" if r.get("cpm") is not None else "",
        })
    st.dataframe(pd.DataFrame(data), hide_index=True, width="stretch")


tab_acc, tab_ticket, tab_be, tab_up, tab_buy = st.tabs(
    ["🏆 Award Accelerator", "🎟️ Ticket", "⚖️ Break-even", "💺 Upgrade", "💵 Buy miles"])

# --- Award Accelerator -----------------------------------------------------------------

with tab_acc:
    st.subheader("Is this Award Accelerator worth it?")
    st.caption("United offers these at checkout: extra award miles, sometimes with PQP "
               "(Premier Accelerator), for a fee.")
    c1, c2, c3 = st.columns(3)
    with c1:
        acc_miles = amount("Miles offered", "acc_miles", "e.g. 4,500")
    with c2:
        acc_pqp = amount("PQP offered", "acc_pqp", "0 if none")
    with c3:
        acc_price = amount("Price ($)", "acc_price", "e.g. 199")

    if acc_price or acc_miles or acc_pqp:
        r = calc.evaluate_accelerator(acc_miles, acc_pqp, acc_price, s)
        if "error" in r:
            st.info(r["error"])
        else:
            LEVEL_BOX[r["level"]](f"**{r['label']}.** You pay {money(acc_price)} and get back about "
                                  f"{money(r['value'])} of value ({r['ratio'] * 100:.0f}¢ per $1).")
            m1, m2, m3 = st.columns(3)
            m1.metric("Value you get", money(r["value"]), f"{money(r['net'])} net",
                      delta_color="normal")
            if r["cpm_paid"] is not None:
                m2.metric("You pay per mile", f"{r['cpm_paid']:.2f}¢",
                          help=f"After the card's earn-back. You value miles at {mile_cents:.2f}¢.")
            if r["breakeven_mile"] is not None:
                m3.metric("Break-even mile value", f"{r['breakeven_mile']:.2f}¢",
                          help="Worth it only if you value miles above this (given your PQP value).")
            for line in r["reasons"]:
                st.markdown(f"- {line}")
            with st.expander("How this was worked out"):
                st.markdown(f"""
| | |
|---|---|
| Accelerator miles | {acc_miles:,.0f} |
| Club card miles on {money(acc_price)} | {r['card_miles']:,.0f} |
| Miles total × {mile_cents:.2f}¢ | {money(r['miles_value'])} |
| PQP (offer {acc_pqp:,.0f} + card {r['card_pqp']:,.0f}) | {r['total_pqp']:,.0f} → {money(r['pqp_value'])} |
| **Value** | **{money(r['value'])}** |
| Price | {money(acc_price)} |
""")
                st.caption("Award Accelerator is charged by United, so it should earn the card's United rate. "
                           "Accelerator miles don't expire and post right away, but buy them only for an award "
                           "you'll actually book: unused miles earn nothing.")

# --- Ticket ---------------------------------------------------------------------------

with tab_ticket:
    st.subheader("Cash, miles, or Money + Miles?")
    st.caption("Counts what each option earns back: card miles, flight miles and PQP on cash fares, and "
               "1 PQP per 100 miles on United-operated awards.")
    c1, c2 = st.columns(2)
    with c1:
        t_cash = amount("Cash price ($)", "t_cash", "e.g. 450")
        t_award = amount("Award price (miles)", "t_award", "e.g. 30K")
        t_mm_miles = amount("Money + Miles: miles", "t_mm_miles", "optional")
    with c2:
        t_earn = amount("Base fare + carrier surcharges ($)", "t_earn", "optional",
                        help="The part of the cash fare that earns miles and PQP (shown on the fare "
                             "breakdown). Left blank, it's estimated as 85% of the cash price.")
        t_taxes = amount("Award taxes & fees ($)", "t_taxes", "e.g. 5.60")
        t_mm_cash = amount("Money + Miles: cash ($)", "t_mm_cash", "optional")

    if t_cash and (t_award or t_mm_miles):
        r = calc.evaluate_ticket(t_cash, t_earn, t_award, t_taxes, t_mm_miles, t_mm_cash, s)
        if "error" in r:
            st.info(r["error"])
        else:
            best = r["best"]
            st.success(f"**Best: {best['option'].name}**, net cost {money(best['net_cost'])}.")
            options_table(r["rows"])
            if r["award_cpm"] is not None:
                cpm = r["award_cpm"]
                verdict = ("above" if cpm > mile_cents else "below")
                box = st.success if cpm > mile_cents else st.warning
                box(f"The award gets **{cpm:.2f}¢ per mile** once taxes and lost earning are counted, "
                    f"{verdict} your {mile_cents:.2f}¢ value. (The simple cash ÷ miles figure is "
                    f"{r['naive_cpm']:.2f}¢, which overstates it.)")
            if not t_earn:
                st.caption(f"Earning fare estimated at {money(r['earnable'])}. Enter the real base fare + "
                           "surcharges for a sharper answer.")
            st.caption("Money + Miles is treated as a cash ticket with miles knocking money off: only the cash "
                       "part earns miles and PQP.")

# --- Break-even -----------------------------------------------------------------------

with tab_be:
    st.subheader("Where's the line?")
    mode = st.radio("I know the…", ["Cash price: how many miles is too many?",
                                     "Miles price: what cash price should I beat?"], horizontal=False)
    if mode.startswith("Cash"):
        c1, c2, c3 = st.columns(3)
        with c1:
            b_cash = amount("Cash price ($)", "b_cash", "e.g. 450")
        with c2:
            b_earn = amount("Base fare + surcharges ($)", "b_earn", "optional")
        with c3:
            b_tax = amount("Award taxes ($)", "b_tax", value="5.60")
        if b_cash:
            r = calc.max_miles_for_cash(b_cash, b_earn, b_tax, s)
            if "error" in r:
                st.info(r["error"])
            else:
                st.metric("Most miles worth spending", f"{r['max_miles']:,}")
                st.markdown(f"If the award costs **fewer** than {r['max_miles']:,} miles, book the award. "
                            f"If it costs more, pay cash: the cash ticket's net cost is {money(r['cash_net'])} "
                            "after what it earns back.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            b_miles = amount("Award price (miles)", "b_miles", "e.g. 30K")
        with c2:
            b_tax2 = amount("Award taxes ($)", "b_tax2", value="5.60")
        if b_miles:
            r = calc.max_cash_for_miles(b_miles, b_tax2, s)
            if "error" in r:
                st.info(r["error"])
            else:
                st.metric("Break-even cash price", money(r["break_even_cash"]))
                st.markdown(f"If the cash fare is **under** {money(r['break_even_cash'])}, pay cash and keep the "
                            "miles. Above it, the award is the better use.")

# --- Upgrade --------------------------------------------------------------------------

with tab_up:
    st.subheader("Is the upgrade worth it?")
    st.caption("Costs are what you pay on top of the ticket you already have.")
    c1, c2 = st.columns(2)
    with c1:
        u_cash = amount("Cash upgrade price ($)", "u_cash", "e.g. 350")
        u_miles = amount("Upgrade with miles: miles", "u_miles", "optional")
        u_fare = amount("Extra cost to buy the higher cabin outright ($)", "u_fare", "optional",
                        help="Higher-cabin fare minus what your current ticket cost.")
    with c2:
        u_hours = st.number_input("Flight time (hours)", min_value=0.5, max_value=20.0, value=5.0, step=0.5)
        u_copay = amount("Upgrade with miles: co-pay ($)", "u_copay", "optional")
        u_worth = amount("What the better seat is worth to you ($)", "u_worth", "optional",
                         help="Your own number: what you'd happily pay for the bigger seat on this flight.")
    u_earns = st.checkbox("Paid upgrades earn flight miles and PQP", value=True,
                          help="United credits PQP and miles on purchased upgrades. Untick if your receipt "
                               "says otherwise.")
    if u_cash or u_miles or u_fare:
        r = calc.evaluate_upgrade(u_hours, u_cash, u_miles, u_copay, u_fare, u_worth, s, u_earns)
        if "error" in r:
            st.info(r["error"])
        else:
            level, text = r["verdict"]
            LEVEL_BOX[level](text)
            options_table(r["rows"])
            best = r["best"]
            if best["per_hour"] is not None:
                st.caption(f"{money(best['per_hour'])} net per flight hour for the cheapest option.")
            for w in r["warnings"]:
                st.warning(w)

# --- Buy miles ------------------------------------------------------------------------

with tab_buy:
    st.subheader("Is this buy-miles sale worth it?")
    c1, c2, c3 = st.columns(3)
    with c1:
        m_price = amount("Price ($)", "m_price", "e.g. 1,175")
    with c2:
        m_miles = amount("Miles", "m_miles", "e.g. 50K")
    with c3:
        m_bonus = amount("Bonus miles", "m_bonus", "optional")
    coded = st.radio("How it codes on your card", [f"United purchase ({card_mult:g}x)", "Other purchase (1x)"],
                     horizontal=True, disabled=not use_card,
                     help="United's buy-miles page is run by Points.com, and the charge often codes as a "
                          "non-United purchase. Check a past statement.")
    united = coded.startswith("United")
    if m_price and (m_miles or m_bonus):
        r = calc.evaluate_buy_miles(m_price, m_miles, m_bonus, s, united)
        if "error" in r:
            st.info(r["error"])
        else:
            LEVEL_BOX[r["level"]](f"**{r['label']}.** {r['total']:,.0f} miles for {money(m_price)}: "
                                  f"{r['cpm_net']:.2f}¢ each after the card earn-back, against your "
                                  f"{mile_cents:.2f}¢ value.")
            m1, m2, m3 = st.columns(3)
            m1.metric("Sticker price", f"{r['cpm_sticker']:.2f}¢/mile")
            m2.metric("After card earn-back", f"{r['cpm_net']:.2f}¢/mile")
            m3.metric("Card earns", f"{r['card_miles']:,.0f} mi", f"{r['card_pqp']:,.0f} PQP", delta_color="off")
            if use_card:
                other = calc.evaluate_buy_miles(m_price, m_miles, m_bonus, s, not united)
                st.caption(f"If it codes as {'1x' if united else f'{card_mult:g}x'} instead: "
                           f"{other['cpm_net']:.2f}¢ per mile ({other['label'].lower()}).")
            st.caption("Buy miles only to top up for a specific award you've found. "
                       "Speculative purchases usually lose value.")

with st.expander("About"):
    st.markdown(f"""
Version {VERSION}. For information only: check prices and rules on united.com before you buy.

**How it decides:** each option becomes one *net cost*: cash paid, plus miles spent at your mile value,
minus what it earns back (Club card miles and PQP, flight miles and PQP on cash fares). Lowest wins.

**MileagePlus rules it uses (2026):** cash fares earn {', '.join(f'{k.replace("Premier ", "")} {v}x' for k, v in calc.FLIGHT_MILES_PER_DOLLAR.items())}
on base fare + surcharges (cap {calc.FLIGHT_MILES_CAP:,}), and 1 PQP per $1 of it. United-operated awards earn 1 PQP per
100 miles. The Club card earns {card_mult:g}x on United and 1 PQP per $15 (cap {calc.CLUB_CARD_PQP_CAP:,}/yr).
PQP-only status lines: {', '.join(f'{k.replace("Premier ", "")} {v:,}' for k, v in calc.PREMIER_THRESHOLDS.items())}.
""")
