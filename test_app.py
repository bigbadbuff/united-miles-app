"""End-to-end tests: run the Streamlit page headlessly and check what each tab shows."""

import re

import pytest
from streamlit.testing.v1 import AppTest

APP = "streamlit_app.py"


def page_text(at: AppTest) -> str:
    """All the HTML cards on the page as plain text."""
    bodies = " ".join(e.proto.body for e in at.get("html"))
    return " ".join(re.sub(r"<[^>]+>", " ", bodies).split())


def fill(at: AppTest, values: dict[str, str]) -> AppTest:
    for key, value in values.items():
        at.text_input(key=key).input(value)
    return at.run()


@pytest.fixture
def app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    return at


def test_page_opens_with_empty_states_and_assumption_chips(app):
    text = page_text(app)
    assert "Mile 1.30¢" in text
    assert "Club card 5x" in text
    assert "Copy the offer from the united.com checkout page" in text


@pytest.mark.parametrize("name", ["acc", "ticket", "be", "up", "buy"])
def test_every_example_renders_a_result(app, name):
    app.button(key=f"ex_{name}").click().run()
    assert not app.exception
    assert "net" in page_text(app) or "miles worth spending" in page_text(app)


def test_award_accelerator_reported_bug_is_not_worth_it(app):
    text = page_text(fill(app, {"acc_miles": "1000", "acc_pqp": "1000", "acc_price": "1000"}))
    assert "Not worth it" in text
    assert "$78.00" in text
    assert "93.50¢" in text
    assert "at least $0.86" in text


def test_ticket_picks_the_award(app):
    text = page_text(fill(app, {"t_cash": "450", "t_award": "25K", "t_taxes": "5.60"}))
    assert "Book: Miles (award)" in text
    assert "$330.24" in text and "$395.89" in text
    assert "1.56¢ per mile" in text and "1.78¢" in text


def test_break_even_from_cash_price(app):
    assert "30,000" in page_text(fill(app, {"b_cash": "450"}))
