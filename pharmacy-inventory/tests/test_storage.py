import json
from datetime import date, datetime, timedelta
import pytest
from stock.batches import batches
from stock.movements import movements, issue_stock
from storage import (build_sample_data, save_data, load_data, attach_stock, open_data)

@pytest.fixture(autouse=True)
def empty_stock_lists():
    batches.clear(); movements.clear()
    yield
    batches.clear(); movements.clear()

def test_sample_data_has_the_expected_records():
    data = build_sample_data()
    assert len(data["products"]) == 6
    assert len(data["batches"]) == 8
    assert len(data["orders"]) == 6
    assert [p["product_id"] for p in data["products"] if p["controlled_schedule"] != "none"] == ["P005", "P006"]

def test_barcodes_are_unique_across_products():
    codes = [c for p in build_sample_data()["products"] for c in p["barcodes"]]
    assert len(codes) == len(set(codes))

def test_sample_dates_are_relative_so_they_never_go_stale():
    now = datetime(2030, 1, 1, 9, 0)
    data = build_sample_data(now=now)
    assert all(b["expiry_date"] > now.date() for b in data["batches"])
    assert data["batches"][0]["expiry_date"] == date(2030, 3, 2)            

def test_near_expiry_batch_is_marked_and_others_are_available():
    statuses = {b["lot_number"]: b["status"] for b in build_sample_data()["batches"]}
    assert statuses["PCM-C"] == "near_expiry"                               
    assert statuses["PCM-A"] == "available"

def test_every_batch_has_a_matching_receive_movement():
    data = build_sample_data()
    for batch in data["batches"]:
        mine = [m for m in data["movements"] if m["batch_id"] == batch["batch_id"]]
        assert [m["type"] for m in mine] == ["receive"]
        assert sum(m["quantity"] for m in mine) == batch["quantity_on_hand"]

def test_sample_orders_are_active_and_scheduled_around_now():
    now = datetime(2026, 12, 2, 9, 0)
    orders = build_sample_data(now=now)["orders"]
    assert all(o["status"] == "active" for o in orders)
    assert orders[0]["scheduled_time"] == now.isoformat()
    assert orders[5]["scheduled_time"] == (now + timedelta(minutes=180)).isoformat()

def test_save_and_load_round_trip(tmp_path):
    path = str(tmp_path / "data.json")
    data = build_sample_data()
    save_data(data, path)
    assert load_data(path) == data                  

def test_saved_file_is_plain_json_with_dates_as_text(tmp_path):
    path = str(tmp_path / "data.json")
    save_data(build_sample_data(), path)
    with open(path) as f:
        saved = json.load(f)
    assert isinstance(saved["batches"][0]["expiry_date"], str)

def test_load_returns_none_when_nothing_is_saved(tmp_path):
    assert load_data(str(tmp_path / "missing.json")) is None

def test_attach_stock_shares_the_same_lists_with_f02():
    data = build_sample_data()
    attach_stock(data, batches, movements)
    assert data["batches"] is batches and data["movements"] is movements
    assert len(batches) == 8 and len(movements) == 8

def test_changes_made_through_f02_are_saved_and_loaded(tmp_path):
    path = str(tmp_path / "data.json")
    data = open_data(batches, movements, path)
    issue_stock("B001", 30)                          
    assert data["batches"][0]["quantity_on_hand"] == 70   
    save_data(data, path)
    batches.clear(); movements.clear()              
    again = open_data(batches, movements, path)
    assert again["batches"][0]["quantity_on_hand"] == 70
    assert again["movements"][-1]["type"] == "issue" and again["movements"][-1]["quantity"] == -30

def test_fresh_start_ignores_the_saved_file(tmp_path):
    path = str(tmp_path / "data.json")
    data = open_data(batches, movements, path)
    issue_stock("B001", 30)
    save_data(data, path)
    new = open_data(batches, movements, path, fresh=True)
    assert new["batches"][0]["quantity_on_hand"] == 100