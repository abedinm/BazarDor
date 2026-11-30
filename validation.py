"""Input checks.

Each check returns a clean value, or raises ValueError with a message the
user can understand. The interface shows that message in a dialog.
"""

from datetime import date, datetime

from price_record import ITEMS, MARKETS

MAX_PRICE = 2000  # Taka per unit; anything higher is almost certainly a typing mistake
MAX_QUANTITY = 200  # for the shopping list (a large family needs a lot of rice)
MAX_FAMILY_SIZE = 15
MAX_BUDGET = 1_000_000  # Taka
EARLIEST_YEAR = 2020


def to_number(text):
    """Turn text into a number. Returns None if it isn't one."""
    try:
        return float(text)
    except ValueError:
        return None


def to_date(text):
    """Turn text written as YYYY-MM-DD into a date. Returns None if it isn't a real date."""
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def check_date(text):
    text = text.strip()
    day = to_date(text)
    if day is None:
        raise ValueError("Date must be a real date written like 2026-10-15.")
    if day > date.today():
        raise ValueError("Date can't be in the future.")
    if day.year < EARLIEST_YEAR:
        raise ValueError(f"Date must be in {EARLIEST_YEAR} or later.")
    # Always give back YYYY-MM-DD with two-digit month and day. strptime also
    # accepts "2026-9-1", and the app compares and sorts dates as text, so an
    # unpadded date would sort after "2026-10-15" and dodge the duplicate check.
    return day.isoformat()


def check_item(item):
    if item not in ITEMS:
        raise ValueError("Please choose an item from the list.")
    return item


def check_market(market):
    if market not in MARKETS:
        raise ValueError("Please choose a market from the list.")
    return market


def check_price(price_text):
    price = to_number(price_text.strip())
    if price is None:
        raise ValueError("Price must be a number, like 85 or 92.50.")
    if not 0 < price <= MAX_PRICE:
        raise ValueError(f"Price must be more than 0 and at most {MAX_PRICE:,} Tk.")
    return round(price, 2)


def check_quantity(quantity_text):
    quantity = to_number(quantity_text.strip())
    if quantity is None:
        raise ValueError("Quantity must be a number, like 2 or 0.5.")
    if not 0 < quantity <= MAX_QUANTITY:
        raise ValueError(f"Quantity must be more than 0 and at most {MAX_QUANTITY}.")
    return quantity


def check_family_size(size_text):
    size = to_number(size_text.strip())
    if size is None or not size.is_integer():
        raise ValueError("Family size must be a whole number, like 4.")
    if not 1 <= size <= MAX_FAMILY_SIZE:
        raise ValueError(f"Family size must be between 1 and {MAX_FAMILY_SIZE}.")
    return int(size)


def check_budget(budget_text):
    """An empty budget is allowed and means "no budget". Returns a number or None."""
    budget_text = budget_text.strip()
    if budget_text == "":
        return None
    budget = to_number(budget_text)
    if budget is None:
        raise ValueError("Budget must be a number, like 5000.")
    if not 0 < budget <= MAX_BUDGET:
        raise ValueError(f"Budget must be more than 0 and at most {MAX_BUDGET:,} Tk.")
    return budget


def check_record(date_text, item, market, price_text):
    """Check every field of a price record. Returns a tuple (date, item, market, price)."""
    return (
        check_date(date_text),
        check_item(item),
        check_market(market),
        check_price(price_text),
    )
