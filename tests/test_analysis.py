import pytest

import analysis


@pytest.fixture
def onion_book(make_book):
    """Onion at three markets, one week apart; prices went up in the second week."""
    return make_book(
        [
            ("2026-10-01", "Onion (Local)", "Karwan Bazar", 60),
            ("2026-10-01", "Onion (Local)", "Supershop", 80),
            ("2026-10-08", "Onion (Local)", "Karwan Bazar", 70),
            ("2026-10-08", "Onion (Local)", "Supershop", 90),
            ("2026-10-08", "Onion (Local)", "Neighbourhood Shop", 80),
        ]
    )


def test_price_stats():
    stats = analysis.price_stats([10, 20, 30, 40])
    assert stats == {
        "average": 25.0,
        "median": 25.0,
        "lowest": 10.0,
        "highest": 40.0,
        "spread": pytest.approx(11.1803, abs=1e-4),
    }


def test_latest_price_by_market_uses_the_newest_date(onion_book):
    prices = analysis.latest_price_by_market(onion_book.records)
    assert prices == {"Karwan Bazar": 70, "Supershop": 90, "Neighbourhood Shop": 80}


def test_average_by_date(onion_book):
    assert analysis.average_by_date(onion_book.records) == {
        "2026-10-01": 70.0,
        "2026-10-08": 80.0,
    }


def test_cheapest_market():
    assert analysis.cheapest_market({"A": 5, "B": 3, "C": 4}) == ("B", 3)
    assert analysis.cheapest_market({}) == (None, None)


def test_price_change_percent(onion_book):
    assert analysis.price_change_percent(onion_book.records) == pytest.approx(100 / 7)
    assert analysis.price_change_percent(onion_book.records[:2]) is None


@pytest.mark.parametrize(
    ("current", "expected"),
    [(95, "Good time to buy"), (105, "Normal price"), (106, "Expensive now")],
)
def test_buy_signal(current, expected):
    assert analysis.buy_signal(current, 100) == expected


@pytest.mark.parametrize(
    ("spread", "expected"), [(4.9, "Stable"), (5, "Moderate"), (15, "Volatile")]
)
def test_stability(spread, expected):
    assert analysis.stability(spread, 100) == expected


def test_analyse_item(onion_book):
    result = analysis.analyse_item(onion_book.records)
    assert result["cheapest_market"] == "Karwan Bazar"
    assert result["cheapest_price"] == 70
    assert result["stats"]["average"] == 80.0
    assert result["usual_average"] == 76.0
    assert result["record_count"] == 5
    assert result["signal"] == "Expensive now"
    assert analysis.analyse_item([]) is None


def test_item_overview_lists_only_items_with_prices(onion_book):
    rows = analysis.item_overview(onion_book)
    assert [row["item"] for row in rows] == ["Onion (Local)"]
    assert rows[0]["unit"] == "kg"


def test_shopping_estimate(make_book):
    book = make_book(
        [
            ("2026-10-01", "Potato", "Karwan Bazar", 30),
            ("2026-10-01", "Potato", "Supershop", 40),
            ("2026-10-01", "Sugar", "Supershop", 120),
        ]
    )
    result = analysis.shopping_estimate(book, {"Potato": 2, "Sugar": 1, "Egg (Farm)": 1})
    assert result["missing"] == ["Egg (Farm)"]
    assert result["total_cheapest"] == 2 * 30 + 120
    assert result["total_average"] == 2 * 35 + 120
    assert result["saving"] == 10
    assert result["lines"][0]["market"] == "Karwan Bazar"


def test_shopping_estimate_of_an_empty_list(make_book):
    result = analysis.shopping_estimate(make_book([]), {})
    assert (result["total_cheapest"], result["total_average"], result["saving"]) == (0, 0, 0)


def test_cost_by_market_leaves_out_markets_missing_an_item(make_book):
    book = make_book(
        [
            ("2026-10-01", "Potato", "Karwan Bazar", 30),
            ("2026-10-01", "Potato", "Supershop", 40),
            ("2026-10-01", "Sugar", "Supershop", 120),
        ]
    )
    assert analysis.cost_by_market(book, {"Potato": 2, "Sugar": 1}) == {"Supershop": 200}
    assert analysis.cost_by_market(book, {}) == {}


@pytest.mark.parametrize(
    ("change", "text"),
    [(None, "not enough history"), (18.75, "up 18.8%"), (-3.0, "down 3.0%"), (0.4, "no change")],
)
def test_change_text(change, text):
    assert analysis.change_text(change) == text


@pytest.mark.parametrize(
    ("asked", "verdict"), [(84, "Fair price"), (92, "A little high"), (93, "Overpriced")]
)
def test_fair_price_check(onion_book, asked, verdict):
    result = analysis.fair_price_check(onion_book.records, asked)
    assert result["verdict"] == verdict
    assert result["average"] == 80.0
    assert result["cheapest_market"] == "Karwan Bazar"


def test_fair_price_check_without_records():
    assert analysis.fair_price_check([], 50) is None


def test_price_alerts_and_good_buys(make_book):
    book = make_book(
        [
            ("2026-10-01", "Onion (Local)", "Karwan Bazar", 50),
            ("2026-10-08", "Onion (Local)", "Karwan Bazar", 60),
            ("2026-10-01", "Sugar", "Supershop", 130),
            ("2026-10-02", "Sugar", "Supershop", 130),
            ("2026-10-08", "Sugar", "Supershop", 110),
        ]
    )
    alerts = analysis.price_alerts(book)
    assert [item for item, _ in alerts] == ["Onion (Local)"]
    assert alerts[0][1] == pytest.approx(20.0)
    assert analysis.good_buys(book) == ["Sugar"]


def test_report_lines(onion_book):
    lines = analysis.report_lines(onion_book)
    assert lines[0] == "BazarDor price report"
    assert "from 5 price records" in lines[1]
    assert lines[3].startswith("Onion (Local)")
    assert "Karwan Bazar" in lines[3]


@pytest.mark.parametrize(("people", "rice"), [(1, 11), (4, 44)])
def test_family_basket(people, rice):
    basket = analysis.family_basket(people)
    assert basket["Rice (Coarse)"] == rice
    assert set(basket) == set(analysis.MONTHLY_PER_PERSON)
    # Every amount is rounded to the nearest half unit
    assert all((amount * 2).is_integer() for amount in basket.values())


def test_price_change_compares_only_markets_present_on_both_dates(make_book):
    # Week 1: two markets. Week 2: the same two, plus a dear one that joined.
    book = make_book(
        [
            ("2026-10-01", "Onion (Local)", "Karwan Bazar", 60),
            ("2026-10-01", "Onion (Local)", "Neighbourhood Shop", 80),
            ("2026-10-08", "Onion (Local)", "Karwan Bazar", 60),
            ("2026-10-08", "Onion (Local)", "Neighbourhood Shop", 80),
            ("2026-10-08", "Onion (Local)", "Supershop", 130),
        ]
    )
    # Nothing got dearer, so the change is 0; the all-market average rose by 24%
    assert analysis.price_change_percent(book.records) == 0
    assert analysis.price_alerts(book) == []


def test_price_change_is_none_when_no_market_is_on_both_dates(make_book):
    book = make_book(
        [
            ("2026-10-01", "Onion (Local)", "Karwan Bazar", 60),
            ("2026-10-08", "Onion (Local)", "Supershop", 90),
        ]
    )
    assert analysis.price_change_percent(book.records) is None
    assert analysis.change_text(analysis.price_change_percent(book.records)) == "not enough history"
