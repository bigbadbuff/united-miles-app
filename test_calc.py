import pytest

import calc
from calc import Settings


def no_card(**kw):
    return Settings(use_card=False, **kw)


# --- parse_amount ---------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("13.6K", 13_600), ("1.2m", 1_200_000), ("$1,200", 1_200), ("500", 500),
    ("", 0), (None, 0), ("abc", 0), ("-5", 0), (" 25k ", 25_000),
])
def test_parse_amount(text, expected):
    assert calc.parse_amount(text) == pytest.approx(expected)


# --- Award Accelerator: the bug that started this --------------------------------

def test_terrible_accelerator_is_not_a_good_deal():
    # $1,000 for 1,000 miles + 1,000 PQP. The old app said "Excellent Deal" ($0.985/PQP < $1.30).
    r = calc.evaluate_accelerator(1_000, 1_000, 1_000, Settings())
    assert r["level"] == "bad"
    assert r["value"] < 200


def test_terrible_accelerator_bad_even_with_generous_pqp_value():
    r = calc.evaluate_accelerator(1_000, 1_000, 1_000, Settings(pqp_mode="fixed", pqp_fixed_value=0.25))
    assert r["level"] == "bad"


def test_overpriced_miles_only_accelerator():
    # 3,000 miles for $105 = 3.5¢ a mile: not worth it at 1.3¢.
    r = calc.evaluate_accelerator(3_000, 0, 105, no_card())
    assert r["level"] == "bad"
    assert r["cpm_paid"] == pytest.approx(3.5)


def test_cheap_accelerator_is_good():
    # 10,000 miles for $90 = 0.9¢ a mile against a 1.3¢ value.
    r = calc.evaluate_accelerator(10_000, 0, 90, no_card())
    assert r["level"] == "good"


def test_club_card_earn_back_counts():
    r = calc.evaluate_accelerator(10_000, 0, 130, Settings(card_pqp_per_dollar=0))
    assert r["card_miles"] == 650  # 5x on $130
    assert r["value"] == pytest.approx((10_000 + 650) * 0.013)
    assert r["cpm_paid"] == pytest.approx((130 - 650 * 0.013) / 10_000 * 100)


def test_breakeven_pqp_value():
    s = no_card()
    r = calc.evaluate_accelerator(4_500, 600, 199, s)
    assert r["breakeven_pqp"] == pytest.approx((199 - 4_500 * 0.013) / 600)


def test_status_goal_crossing_threshold_counts_tier_value():
    s = no_card(pqp_mode="goal", pqp_projected=11_500, pqp_target=12_000, tier_value=800)
    r = calc.evaluate_accelerator(2_000, 600, 300, s)
    assert r["pqp_value"] == 800
    assert r["level"] == "good"


def test_status_goal_short_of_threshold_is_worth_nothing():
    s = no_card(pqp_mode="goal", pqp_projected=10_000, pqp_target=12_000, tier_value=800)
    r = calc.evaluate_accelerator(2_000, 600, 300, s)
    assert r["pqp_value"] == 0
    assert r["level"] == "bad"
    assert any("short" in line for line in r["reasons"])


def test_accelerator_needs_price():
    assert "error" in calc.evaluate_accelerator(1_000, 0, 0, Settings())


# --- Card ---------------------------------------------------------------------

def test_card_earn_off_and_non_united():
    assert calc.card_earn(100, no_card()) == (0, 0)
    miles, pqp = calc.card_earn(150, Settings(), united_purchase=False)
    assert miles == 150 and pqp == pytest.approx(10)
    assert calc.card_earn(150, Settings())[0] == 750


# --- Ticket ---------------------------------------------------------------------

def test_ticket_counts_award_taxes_and_lost_earning():
    s = Settings(card_pqp_per_dollar=0)
    r = calc.evaluate_ticket(300, 260, 25_000, 5.60, 0, 0, s)
    cash = r["rows"][0]["option"]
    assert cash.flight_miles == 260 * 5
    assert cash.card_miles == 1_500
    # Naive cpm ignores what the cash fare earns, so it's higher than the true cpm.
    assert r["award_cpm"] < r["naive_cpm"]
    expected_saved = (300 - (1_300 + 1_500) * 0.013) - (5.60 - 28 * 0.013)
    assert r["award_cpm"] == pytest.approx(expected_saved / 25_000 * 100)


def test_ticket_cheap_cash_beats_expensive_award():
    r = calc.evaluate_ticket(150, None, 25_000, 5.60, 0, 0, Settings())
    assert r["best"]["option"].name == "Cash"


def test_ticket_expensive_cash_picks_award():
    r = calc.evaluate_ticket(1_200, None, 30_000, 5.60, 0, 0, Settings())
    assert r["best"]["option"].name == "Miles (award)"


def test_money_miles_only_cash_portion_earns():
    s = no_card()
    o = calc.money_miles_option(10_000, 200, 400, 340, s)  # taxes in fare = 60
    assert o.flight_miles == (200 - 60) * 5
    assert o.pqp == 140


def test_status_raises_flight_earning():
    o = calc.cash_option(1_000, 900, Settings(status="Premier 1K", use_card=False))
    assert o.flight_miles == 9_900


# --- Break-even ---------------------------------------------------------------------

def test_max_miles_for_cash_matches_net_costs():
    s = no_card()
    r = calc.max_miles_for_cash(500, 425, 5.60, s)
    cash_net = calc.cash_option(500, 425, s).net_cost(s)
    assert calc.award_option(r["max_miles"], 5.60, s).net_cost(s) <= cash_net
    assert calc.award_option(r["max_miles"] + 100, 5.60, s).net_cost(s) > cash_net


def test_max_cash_for_miles_round_trip():
    s = Settings()
    be = calc.max_cash_for_miles(25_000, 5.60, s)["break_even_cash"]
    award = calc.award_option(25_000, 5.60, s).net_cost(s)
    assert calc.cash_option(be, be * 0.85, s).net_cost(s) >= award
    assert calc.cash_option(be - 1, (be - 1) * 0.85, s).net_cost(s) < award


# --- Buy miles ------------------------------------------------------------------------

def test_buy_miles_at_list_price_is_bad():
    r = calc.evaluate_buy_miles(1_750, 50_000, 0, no_card())  # 3.5¢
    assert r["level"] == "bad"


def test_buy_miles_sale_with_card():
    # 50K + 25K bonus for $1,050 = 1.4¢ sticker; the card brings it under 1.3¢.
    r = calc.evaluate_buy_miles(1_050, 50_000, 25_000, Settings(), united_purchase=True)
    assert r["cpm_sticker"] == pytest.approx(1.4)
    assert r["cpm_net"] < 1.4
    one_x = calc.evaluate_buy_miles(1_050, 50_000, 25_000, Settings(), united_purchase=False)
    assert one_x["cpm_net"] > r["cpm_net"]


# --- Upgrade ----------------------------------------------------------------------------

def test_upgrade_picks_cheapest_and_respects_worth():
    s = no_card()
    r = calc.evaluate_upgrade(6, 400, 20_000, 100, 900, 300, s, paid_upgrade_earns=False)
    assert r["best"]["option"].name == "Miles + co-pay upgrade"  # 100 + 260 = 360
    assert r["verdict"][0] == "bad"  # 360 > 300
    r = calc.evaluate_upgrade(6, 400, 20_000, 100, 900, 500, s, paid_upgrade_earns=False)
    assert r["verdict"][0] == "good"


def test_upgrade_needs_a_price():
    assert "error" in calc.evaluate_upgrade(5, 0, 0, 0, 0, 0, Settings())
