"""Smoke tests for the Tkinter window: build the whole app and use each tab.

They need a display. Without one they are skipped, unless the environment
variable BAZARDOR_REQUIRE_GUI is set (CI sets it, so they can't be skipped
there by accident). On Linux CI runs them under Xvfb.
"""

import json
import os
import tkinter as tk
from tkinter import messagebox

import pytest

from main import BazarDorApp
from ui import COLORS

ROWS = [
    ("2026-10-01", "Onion (Local)", "Karwan Bazar", 60),
    ("2026-10-01", "Onion (Local)", "Supershop", 80),
    ("2026-10-08", "Onion (Local)", "Karwan Bazar", 70),
    ("2026-10-08", "Onion (Local)", "Supershop", 90),
    ("2026-10-08", "Potato", "Karwan Bazar", 30),
    ("2026-10-08", "Potato", "Supershop", 40),
]


@pytest.fixture(scope="session")
def root():
    # One Tk for the whole run: creating a new Tk for every test sometimes
    # fails on Windows with 'invalid command name "tcl_findLibrary"'.
    try:
        tk_root = tk.Tk()
    except tk.TclError as error:
        if os.environ.get("BAZARDOR_REQUIRE_GUI"):
            raise
        pytest.skip(f"no display for Tkinter: {error}")
    tk_root.withdraw()
    yield tk_root
    tk_root.destroy()


@pytest.fixture
def window(root):
    """A fresh, hidden window for each test, standing in for the main window."""
    top = tk.Toplevel(root)
    top.withdraw()
    yield top
    top.destroy()


@pytest.fixture
def dialogs(monkeypatch):
    """Record message boxes instead of showing them (they would wait for a click)."""
    shown = []
    for kind in ("showerror", "showinfo", "showwarning"):
        monkeypatch.setattr(
            messagebox, kind, lambda title, text, kind=kind: shown.append((kind, title, text))
        )
    monkeypatch.setattr(messagebox, "askyesno", lambda title, text: True)
    return shown


@pytest.fixture
def app(window, dialogs, make_book):
    return BazarDorApp(window, make_book(ROWS))


def table_rows(table):
    return [table.item(row, "values") for row in table.get_children()]


def type_into(entry, text):
    entry.delete(0, "end")
    entry.insert(0, text)


def test_the_window_opens_with_five_tabs(app):
    tabs = [app.tabs.tab(tab, "text") for tab in app.tabs.tabs()]
    assert tabs == ["Prices", "Fair Price Check", "Analysis", "Price Board", "Shopping List"]
    assert app.message.cget("text") == "Loaded 6 price records."
    assert len(table_rows(app.prices_tab.table)) == 6
    assert [row[0] for row in table_rows(app.board_tab.table)] == ["Onion (Local)", "Potato"]


def test_add_a_price_from_the_form(app, data_file, dialogs):
    tab = app.prices_tab
    type_into(tab.date_entry, "2026-10-09")
    tab.item_box.set("Sugar")
    tab.market_box.set("Supershop")
    type_into(tab.price_entry, "120")
    tab.add_record()

    assert dialogs == []
    assert table_rows(tab.table)[0][1:5] == ("2026-10-09", "Sugar", "Supershop", "120.00")
    with open(data_file) as file:
        assert len(json.load(file)) == 7  # saved straight away
    assert "Sugar" in [row[0] for row in table_rows(app.board_tab.table)]


def test_a_bad_price_shows_an_error_and_adds_nothing(app, dialogs):
    type_into(app.prices_tab.price_entry, "free")
    app.prices_tab.add_record()
    assert dialogs[0][:2] == ("showerror", "Please check")
    assert len(app.book.records) == 6


def test_update_and_delete_the_selected_row(app, dialogs):
    tab = app.prices_tab
    newest = tab.table.get_children()[0]
    tab.table.selection_set(newest)
    tab.on_row_click(None)
    type_into(tab.price_entry, "45")
    tab.update_record()
    assert app.book.find_record(6).price == 45.0

    tab.table.selection_set(tab.table.get_children()[0])
    tab.on_row_click(None)
    tab.delete_record()
    assert app.book.find_record(6) is None
    assert dialogs == []


def test_fair_price_check(app):
    tab = app.fair_tab
    tab.item_box.set("Onion (Local)")
    type_into(tab.price_entry, "93")
    tab.check()
    assert tab.verdict_label.cget("text") == "Overpriced"
    assert "Karwan Bazar" in tab.details_label.cget("text")


def test_analysis_and_price_board(app):
    app.show_item_analysis("Onion (Local)")
    assert app.tabs.select() == str(app.analysis_tab.frame)
    assert app.analysis_tab.signal_label.cget("text") == "Expensive now"
    assert "Onion (Local) is up" in app.board_tab.alert_label.cget("text")


def test_shopping_list_with_family_basket_and_budget(app):
    tab = app.shopping_tab
    type_into(tab.family_entry, "2")
    tab.load_basket()
    type_into(tab.budget_entry, "200")
    tab.estimate()
    text = tab.result_label.cget("text")
    assert "Each item at its cheapest market" in text
    assert "Over your 200 Tk budget by 60.00 Tk" in text
    assert "No prices yet for:" in text
    assert len(table_rows(tab.estimate_table)) == 2  # onion and potato have prices


def test_a_new_message_stays_highlighted_for_its_full_time(app, window):
    def pending():
        return window.tk.splitlist(window.tk.call("after", "info"))

    app.say("First message")
    first_fade = app.fade_job
    app.say("Second message, a moment later")
    # The first message's fade must not grey out the second one early
    assert first_fade not in pending()
    assert app.fade_job in pending()

    app.fade_message()
    assert app.fade_job is None
    assert str(app.message.cget("foreground")) == COLORS["muted"]


def test_the_search_stays_after_adding_updating_and_deleting(app):
    tab = app.prices_tab
    tab.filter_item.set("Potato")
    tab.search_records()
    assert len(table_rows(tab.table)) == 2

    type_into(tab.date_entry, "2026-10-09")
    tab.item_box.set("Potato")
    tab.market_box.set("Neighbourhood Shop")
    type_into(tab.price_entry, "33")
    tab.add_record()
    # Only potato rows are shown, including the new one; the filter wasn't reset
    assert tab.filter_item.get() == "Potato"
    assert {row[2] for row in table_rows(tab.table)} == {"Potato"}
    assert len(table_rows(tab.table)) == 3

    tab.table.selection_set(tab.table.get_children()[0])
    tab.on_row_click(None)
    type_into(tab.price_entry, "34")
    tab.update_record()
    assert {row[2] for row in table_rows(tab.table)} == {"Potato"}

    tab.table.selection_set(tab.table.get_children()[0])
    tab.on_row_click(None)
    tab.delete_record()
    assert len(table_rows(tab.table)) == 2
    assert tab.filter_item.get() == "Potato"


def test_show_all_clears_the_search(app):
    tab = app.prices_tab
    tab.filter_item.set("Potato")
    tab.filter_market.set("Supershop")
    tab.search_records()
    assert len(table_rows(tab.table)) == 1
    tab.show_all()
    assert (tab.filter_item.get(), tab.filter_market.get()) == ("All", "All")
    assert len(table_rows(tab.table)) == 6
