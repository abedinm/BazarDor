import json
import os

import pytest

import analysis
from price_book import PriceBook
from price_record import PriceRecord


def test_price_record_round_trips_through_a_dictionary():
    record = PriceRecord(7, "2026-10-15", "Egg (Farm)", "Supershop", 150.0)
    copy = PriceRecord.from_dict(record.to_dict())
    assert copy.to_dict() == record.to_dict()
    assert copy.unit() == "dozen"
    assert copy.key() == ("2026-10-15", "Egg (Farm)", "Supershop")
    assert str(copy) == "#7 2026-10-15 Egg (Farm) at Supershop: 150.00 Tk/dozen"


def test_a_missing_file_gives_an_empty_book(data_file):
    book = PriceBook(data_file)
    assert book.records == []
    assert "No saved prices yet" in book.load_message


def test_add_find_update_delete(data_file):
    book = PriceBook(data_file)
    first = book.add_record("2026-10-01", "Potato", "Karwan Bazar", "30")
    second = book.add_record("2026-10-01", "Potato", "Supershop", "38.5")
    assert (first.record_id, second.record_id) == (1, 2)
    assert book.find_record(2) is second
    assert book.find_record(99) is None

    book.update_record(2, "2026-10-02", "Potato", "Supershop", "36")
    assert (second.date, second.price) == ("2026-10-02", 36.0)
    # The old key is free again, so a new record can use it
    book.add_record("2026-10-01", "Potato", "Supershop", "38")

    book.delete_record(1)
    assert book.find_record(1) is None
    assert [record.record_id for record in book.records] == [2, 3]


def test_add_rejects_a_second_price_for_the_same_day_item_and_market(data_file):
    book = PriceBook(data_file)
    book.add_record("2026-10-01", "Sugar", "Supershop", "120")
    with pytest.raises(ValueError, match="already recorded"):
        book.add_record("2026-10-01", "Sugar", "Supershop", "125")


def test_update_rejects_moving_onto_the_key_of_another_record(data_file):
    book = PriceBook(data_file)
    book.add_record("2026-10-01", "Sugar", "Supershop", "120")
    book.add_record("2026-10-02", "Sugar", "Supershop", "122")
    with pytest.raises(ValueError, match="already recorded"):
        book.update_record(2, "2026-10-01", "Sugar", "Supershop", "122")


def test_update_and_delete_need_an_existing_id(data_file):
    book = PriceBook(data_file)
    with pytest.raises(ValueError, match="No record"):
        book.update_record(5, "2026-10-01", "Sugar", "Supershop", "120")
    with pytest.raises(ValueError, match="No record"):
        book.delete_record(5)


def test_search_filters_by_item_and_market(make_book):
    book = make_book(
        [
            ("2026-10-01", "Potato", "Karwan Bazar", 30),
            ("2026-10-01", "Potato", "Supershop", 38),
            ("2026-10-01", "Sugar", "Supershop", 120),
        ]
    )
    assert len(book.search()) == 3
    assert len(book.search(item="Potato")) == 2
    assert len(book.search(market="Supershop")) == 2
    assert len(book.search("Potato", "Supershop")) == 1
    assert len(book.records_for("Sugar")) == 1


def test_newest_first_sorts_by_date_then_id(make_book):
    book = make_book(
        [
            ("2026-10-01", "Potato", "Karwan Bazar", 30),
            ("2026-10-08", "Potato", "Karwan Bazar", 32),
            ("2026-10-08", "Potato", "Supershop", 40),
        ]
    )
    assert [record.record_id for record in book.newest_first(book.records)] == [3, 2, 1]


def test_save_then_load_keeps_every_record(data_file):
    book = PriceBook(data_file)
    book.add_record("2026-10-01", "Onion (Local)", "Karwan Bazar", "76")
    book.add_record("2026-10-01", "Onion (Local)", "Supershop", "88.25")
    assert book.save()

    again = PriceBook(data_file)
    assert [record.to_dict() for record in again.records] == [
        record.to_dict() for record in book.records
    ]
    assert again.load_message == "Loaded 2 price records."


def test_load_skips_broken_unknown_and_duplicate_records(data_file):
    entries = [
        {"id": 1, "date": "2026-10-01", "item": "Potato", "market": "Karwan Bazar", "price": 30},
        {"id": 2, "date": "2026-10-01", "item": "Mango", "market": "Karwan Bazar", "price": 90},
        {"id": 3, "date": "2026-10-01", "item": "Potato", "market": "Gulshan", "price": 30},
        {"id": 4, "date": "2026-10-01", "item": "Potato", "market": "Supershop", "price": 0},
        {"id": 1, "date": "2026-10-02", "item": "Potato", "market": "Supershop", "price": 35},
        {"id": 6, "date": "2026-10-01", "item": "Potato", "market": "Karwan Bazar", "price": 31},
        {"id": 7, "date": "2026-10-01", "item": "Potato"},
        {"id": "x", "date": "2026-10-01", "item": "Potato", "market": "Supershop", "price": 35},
    ]
    with open(data_file, "w") as file:
        json.dump(entries, file)

    book = PriceBook(data_file)
    assert [record.record_id for record in book.records] == [1]
    assert book.load_message == "Loaded 1 price records. Skipped 7 broken or duplicate records."


def test_a_damaged_file_is_copied_aside_and_the_book_starts_empty(tmp_path, data_file):
    with open(data_file, "w") as file:
        file.write('[{"id": 1, "date": ')

    book = PriceBook(data_file)
    assert book.records == []
    assert "damaged" in book.load_message
    backup = tmp_path / "prices_damaged.json"
    assert backup.read_text() == '[{"id": 1, "date": '


def test_new_ids_follow_the_highest_id_in_use(make_book):
    book = make_book(
        [
            ("2026-10-01", "Potato", "Karwan Bazar", 30),
            ("2026-10-01", "Potato", "Supershop", 38),
        ]
    )
    record = book.add_record("2026-10-02", "Potato", "Supershop", "37")
    assert record.record_id == 3


def test_export_report_writes_one_line_per_entry(tmp_path, data_file):
    book = PriceBook(data_file)
    report = tmp_path / "report.txt"
    assert book.export_report(["first", "second"], str(report))
    assert report.read_text(encoding="utf-8") == "first\nsecond\n"
    assert not book.export_report(["x"], str(tmp_path / "missing" / "report.txt"))


def test_an_unpadded_date_is_the_same_day_as_the_padded_one(data_file):
    book = PriceBook(data_file)
    book.add_record("2026-10-05", "Sugar", "Supershop", "120")
    with pytest.raises(ValueError, match="already recorded"):
        book.add_record("2026-10-5", "Sugar", "Supershop", "125")


def test_an_unpadded_date_sorts_in_date_order(data_file):
    book = PriceBook(data_file)
    october = book.add_record("2026-10-15", "Sugar", "Supershop", "120")
    september = book.add_record("2026-9-1", "Sugar", "Supershop", "110")
    assert september.date == "2026-09-01"
    assert book.newest_first(book.records) == [october, september]


@pytest.mark.parametrize("content", ["null", "5", '"prices"', '{"id": 1, "date": "2026-10-01"}'])
def test_json_that_is_not_a_list_counts_as_damaged(tmp_path, data_file, content):
    with open(data_file, "w") as file:
        file.write(content)

    book = PriceBook(data_file)
    assert book.records == []
    assert "damaged" in book.load_message
    assert (tmp_path / "prices_damaged.json").read_text() == content


def test_a_file_that_is_not_text_counts_as_damaged(tmp_path, data_file):
    with open(data_file, "wb") as file:
        file.write(b"\xff\xfe\x00\x81 not text")

    book = PriceBook(data_file)
    assert book.records == []
    assert "damaged" in book.load_message
    assert (tmp_path / "prices_damaged.json").read_bytes() == b"\xff\xfe\x00\x81 not text"


def test_an_unreadable_data_file_does_not_crash_and_is_not_overwritten(data_file):
    os.mkdir(data_file)  # a folder where the file should be: open() raises an OSError

    book = PriceBook(data_file)
    assert book.records == []
    assert "Could not read the data file" in book.load_message
    book.add_record("2026-10-01", "Sugar", "Supershop", "120")
    assert not book.save()
    assert os.path.isdir(data_file)


def test_the_damaged_copy_sits_next_to_the_data_file(tmp_path):
    folder = tmp_path / "backup.json.d"
    folder.mkdir()
    data_file = folder / "prices.json"
    data_file.write_text("not json")

    PriceBook(str(data_file))
    assert (folder / "prices_damaged.json").read_text() == "not json"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("date", 20261015),  # a number: crashed sorting and analysis
        ("date", "yesterday"),
        ("date", "2026-02-30"),
        ("item", ["Potato"]),  # a list: crashed the load with "unhashable type"
        ("market", {"name": "Supershop"}),
        ("price", float("nan")),
        ("price", float("inf")),
    ],
)
def test_a_record_with_a_field_of_the_wrong_kind_is_skipped(data_file, field, value):
    good = {"id": 1, "date": "2026-10-01", "item": "Potato", "market": "Karwan Bazar", "price": 30}
    bad = {"id": 2, "date": "2026-10-01", "item": "Potato", "market": "Supershop", "price": 35}
    bad[field] = value
    with open(data_file, "w") as file:
        json.dump([good, bad], file)  # writes NaN and Infinity as Python's json does

    book = PriceBook(data_file)
    assert [record.record_id for record in book.records] == [1]
    assert "Skipped 1" in book.load_message
    analysis.item_overview(book)  # must not crash


def test_an_unpadded_date_in_the_file_is_padded_and_still_counts_as_a_duplicate(data_file):
    entries = [
        {"id": 1, "date": "2026-9-1", "item": "Potato", "market": "Karwan Bazar", "price": 30},
        {"id": 2, "date": "2026-09-01", "item": "Potato", "market": "Karwan Bazar", "price": 31},
    ]
    with open(data_file, "w") as file:
        json.dump(entries, file)

    book = PriceBook(data_file)
    assert [record.to_dict()["date"] for record in book.records] == ["2026-09-01"]
    assert "Skipped 1" in book.load_message


def test_save_leaves_no_temporary_file(tmp_path, data_file):
    book = PriceBook(data_file)
    book.add_record("2026-10-01", "Sugar", "Supershop", "120")
    assert book.save()
    assert sorted(path.name for path in tmp_path.iterdir()) == ["prices.json"]


def test_a_save_that_fails_part_way_keeps_the_old_file(tmp_path, data_file, monkeypatch):
    book = PriceBook(data_file)
    book.add_record("2026-10-01", "Sugar", "Supershop", "120")
    assert book.save()
    saved = (tmp_path / "prices.json").read_text()

    def disk_full(data, file, **options):
        file.write('[{"id": 1, "da')  # half a record, then the disk is full
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(json, "dump", disk_full)
    book.add_record("2026-10-02", "Sugar", "Supershop", "125")
    assert not book.save()
    assert (tmp_path / "prices.json").read_text() == saved
    assert sorted(path.name for path in tmp_path.iterdir()) == ["prices.json"]
    assert len(PriceBook(data_file).records) == 1


def test_save_works_with_a_file_name_without_a_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    book = PriceBook("prices.json")
    book.add_record("2026-10-01", "Sugar", "Supershop", "120")
    assert book.save()
    assert len(PriceBook("prices.json").records) == 1
