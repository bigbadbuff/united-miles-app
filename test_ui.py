"""Tests for the HTML building blocks in ui.py."""

import ui


def test_esc_escapes_html_and_renders_bold():
    assert ui.esc("<script>x</script> **yes**") == "&lt;script&gt;x&lt;/script&gt; <b>yes</b>"


def test_money_formats_negative_with_leading_minus():
    assert ui.money(-922) == "-$922.00"
    assert ui.money(1234.5) == "$1,234.50"


def test_bar_pct_is_relative_to_largest_and_clamped():
    assert ui.bar_pct(50, 100) == 50
    assert ui.bar_pct(500, 100) == 100
    assert ui.bar_pct(0.001, 100) == ui.BAR_MIN_PCT


def test_bar_pct_is_zero_for_nothing_or_negative():
    assert ui.bar_pct(0, 100) == 0
    assert ui.bar_pct(-5, 100) == 0
    assert ui.bar_pct(5, 0) == 0


def test_verdict_card_uses_level_accent_and_kicker():
    card = ui.verdict_card("bad", "Not worth it", stats=[("Value", "$78.00", "")], reasons=["a <b>"])
    assert ui.ACCENTS["bad"] in card
    assert ">Verdict<" in card
    assert "$78.00" in card
    assert "a &lt;b&gt;" in card


def test_verdict_card_falls_back_to_fair_for_unknown_level():
    assert ui.ACCENTS["fair"] in ui.verdict_card("odd", "x")


def test_pay_vs_get_scales_the_smaller_bar():
    bars = ui.pay_vs_get(1000, 78, "#123456")
    assert "width:100.0%" in bars
    assert "width:7.8%" in bars
    assert "$78.00" in bars


def test_option_cards_mark_only_the_best():
    rows = [{"name": "Cash", "net": 395.89, "details": [("You pay", "$450.00")]},
            {"name": "Miles (award)", "net": 330.24, "details": [("You pay", "$5.60")]}]
    html = ui.option_cards(rows, "Miles (award)", extra={"Cash": [("Note", "x")]})
    assert html.count("ud-badge") == 1
    assert html.count('class="ud-option best"') == 1
    assert html.index("Best") > html.index("Miles (award)")
    assert "<dt>Note</dt>" in html


def test_hero_escapes_chips():
    assert "&lt;i&gt;" in ui.hero("T", "L", ["<i>"])
