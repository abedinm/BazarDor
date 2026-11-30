"""Shared test helpers.

The tests only use the logic modules (no Tkinter window), so they run anywhere.
"""

import json

import pytest

from price_book import PriceBook


@pytest.fixture
def data_file(tmp_path):
    """Path (as text, like the app uses) of a data file in a temporary folder."""
    return str(tmp_path / "prices.json")


@pytest.fixture
def make_book(data_file):
    """Build a PriceBook from a list of (date, item, market, price) tuples."""

    def build(rows):
        records = [
            {"id": number, "date": day, "item": item, "market": market, "price": price}
            for number, (day, item, market, price) in enumerate(rows, start=1)
        ]
        with open(data_file, "w") as file:
            json.dump(records, file)
        return PriceBook(data_file)

    return build
