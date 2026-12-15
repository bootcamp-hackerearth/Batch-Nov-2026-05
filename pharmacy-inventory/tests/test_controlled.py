import pytest
from controlled.ledger import add_ledger_entry, get_ledger_balance
from controlled.handover import shift_handover


def make_data():
    return {
        "products": [
            {"product_id": "MORPH", "name": "Morphine", "controlled_schedule": "X"},
            {"product_id": "PARA", "name": "Paracetamol", "controlled_schedule": None},
        ],
        "ledger": [],
    }


def test_new_drug_balance_is_zero():
    data = make_data()
    assert get_ledger_balance(data, "MORPH", "WARD-3") == 0


def test_receive_adds_to_balance():
    data = make_data()
    add_ledger_entry(data, "MORPH", "WARD-3", "M1", 20)
    assert get_ledger_balance(data, "MORPH", "WARD-3") == 20


def test_dispense_reduces_balance():
    data = make_data()
    add_ledger_entry(data, "MORPH", "WARD-3", "M1", 20)
    add_ledger_entry(data, "MORPH", "WARD-3", "M2", -2)
    assert get_ledger_balance(data, "MORPH", "WARD-3") == 18


def test_balance_cannot_go_below_zero():
    data = make_data()
    add_ledger_entry(data, "MORPH", "WARD-3", "M1", 2)
    with pytest.raises(ValueError):
        add_ledger_entry(data, "MORPH", "WARD-3", "M2", -5)


# ---------- Handover tests ----------

def test_T04_same_staff_twice_rejected():
    data = make_data()
    result = shift_handover(data, "WARD-3", [{"product_id": "MORPH", "counted": 20}],
                            "NURSE-1", "NURSE-1")
    assert result["status_code"] == 422


def test_T05_missing_stock_opens_case():
    data = make_data()
    add_ledger_entry(data, "MORPH", "WARD-3", "M1", 20)
    result = shift_handover(data, "WARD-3", [{"product_id": "MORPH", "counted": 18}],
                            "NURSE-1", "NURSE-2")
    case = result["discrepancies"][0]
    assert case["variance"] == -2
    assert case["status"] == "open"


def test_count_matches_no_case():
    data = make_data()
    add_ledger_entry(data, "MORPH", "WARD-3", "M1", 20)
    result = shift_handover(data, "WARD-3", [{"product_id": "MORPH", "counted": 20}],
                            "NURSE-1", "NURSE-2")
    assert result["status_code"] == 200
    assert result["discrepancies"] == []


def test_non_controlled_drug_rejected():
    data = make_data()
    result = shift_handover(data, "WARD-3", [{"product_id": "PARA", "counted": 100}],
                            "NURSE-1", "NURSE-2")
    assert result["status_code"] == 422