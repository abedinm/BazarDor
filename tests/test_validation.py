from datetime import date, timedelta

import pytest

from validation import (
    MAX_BUDGET,
    MAX_FAMILY_SIZE,
    MAX_PRICE,
    MAX_QUANTITY,
    check_budget,
    check_date,
    check_family_size,
    check_item,
    check_market,
    check_price,
    check_quantity,
    check_record,
    to_date,
    to_number,
)


def test_to_number():
    assert to_number("92.50") == 92.5
    assert to_number("abc") is None
    assert to_number("") is None


def test_to_date():
    assert to_date("2026-10-15") == date(2026, 10, 15)
    assert to_date("2026-02-30") is None
    assert to_date("15/10/2026") is None


def test_check_date_accepts_a_real_past_date():
    assert check_date("  2026-10-15 ") == "2026-10-15"


@pytest.mark.parametrize(
    ("text", "expected"),
    [("2026-9-1", "2026-09-01"), ("2026-10-5", "2026-10-05"), ("2026-1-01", "2026-01-01")],
)
def test_check_date_pads_month_and_day(text, expected):
    assert check_date(text) == expected


@pytest.mark.parametrize("text", ["", "yesterday", "2026-13-01", "2026-02-30"])
def test_check_date_rejects_text_that_is_not_a_date(text):
    with pytest.raises(ValueError, match="real date"):
        check_date(text)


def test_check_date_rejects_the_future():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    with pytest.raises(ValueError, match="future"):
        check_date(tomorrow)


def test_check_date_rejects_very_old_dates():
    with pytest.raises(ValueError, match="2020 or later"):
        check_date("2019-12-31")


def test_check_item_and_market():
    assert check_item("Potato") == "Potato"
    assert check_market("Karwan Bazar") == "Karwan Bazar"
    with pytest.raises(ValueError):
        check_item("Mango")
    with pytest.raises(ValueError):
        check_market("Gulshan")


@pytest.mark.parametrize(("text", "expected"), [("85", 85.0), (" 92.456 ", 92.46)])
def test_check_price_rounds_to_paisa(text, expected):
    assert check_price(text) == expected


@pytest.mark.parametrize("text", ["", "free", "0", "-5", str(MAX_PRICE + 1), "nan", "inf"])
def test_check_price_rejects_bad_prices(text):
    with pytest.raises(ValueError):
        check_price(text)


def test_check_price_allows_the_maximum():
    assert check_price(str(MAX_PRICE)) == MAX_PRICE


def test_check_quantity():
    assert check_quantity("0.5") == 0.5
    for text in ["0", "-1", "two", str(MAX_QUANTITY + 1)]:
        with pytest.raises(ValueError):
            check_quantity(text)


def test_check_family_size():
    assert check_family_size("4") == 4
    assert check_family_size("4.0") == 4
    for text in ["0", "2.5", "four", str(MAX_FAMILY_SIZE + 1)]:
        with pytest.raises(ValueError):
            check_family_size(text)


def test_check_budget():
    assert check_budget("") is None
    assert check_budget("   ") is None
    assert check_budget("15000") == 15000
    for text in ["0", "-100", "lots", str(MAX_BUDGET + 1)]:
        with pytest.raises(ValueError):
            check_budget(text)


def test_check_record_returns_every_clean_field():
    assert check_record("2026-10-15", "Sugar", "Supershop", "120") == (
        "2026-10-15",
        "Sugar",
        "Supershop",
        120.0,
    )
