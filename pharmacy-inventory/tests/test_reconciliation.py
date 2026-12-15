import pytest
from reports.reconciliation import reconciliation_report

@pytest.fixture
def ledger_data():
    return [
        {
            "product_id": "P001",
            "location": "Pharmacy",
            "ledger": 20,
            "is_controlled": True
        },
        {
            "product_id": "P002",
            "location": "Ward",
            "ledger": 100,
            "is_controlled": False
        }
    ]

@pytest.fixture
def physical_counts():
    return [
        {
            "product_id": "P001",
            "location": "Pharmacy",
            "counted": 22
        },
        {
            "product_id": "P002",
            "location": "Ward",
            "counted": 95
        }
    ]

def test_reconciliation_report_returns_records(ledger_data, physical_counts):
    report, discrepancies = reconciliation_report(
        ledger_data, physical_counts
    )

    assert len(report) == 2
    assert report[0]["product_id"] == "P001"
    assert report[0]["variance"] == 2
    assert report[1]["product_id"] == "P002"
    assert report[1]["variance"] == -5

def test_controlled_positive_variance_creates_case(ledger_data, physical_counts):
    report, discrepancies = reconciliation_report(
        ledger_data, physical_counts
    )

    assert len(discrepancies) == 1
    assert discrepancies[0]["case_id"] == "D001"
    assert discrepancies[0]["product_id"] == "P001"
    assert discrepancies[0]["variance"] == 2
    assert discrepancies[0]["status"] == "open"

def test_non_controlled_variance_does_not_create_case(ledger_data, physical_counts):
    report, discrepancies = reconciliation_report(
        ledger_data, physical_counts
    )

    assert all(
        case["product_id"] != "P002"
        for case in discrepancies
    )

def test_zero_variance_does_not_create_case():
    ledger = [
        {
            "product_id": "P001",
            "location": "Pharmacy",
            "ledger": 20,
            "is_controlled": True
        }
    ]

    counts = [
        {
            "product_id": "P001",
            "location": "Pharmacy",
            "counted": 20
        }
    ]

    report, discrepancies = reconciliation_report(ledger, counts)

    assert report[0]["variance"] == 0
    assert discrepancies == []

def test_unmatched_product_is_not_reconciled():
    ledger = [
        {
            "product_id": "P001",
            "location": "Pharmacy",
            "ledger": 20,
            "is_controlled": True
        }
    ]

    counts = [
        {
            "product_id": "P002",
            "location": "Pharmacy",
            "counted": 25
        }
    ]

    report, discrepancies = reconciliation_report(ledger, counts)

    assert report == []
    assert discrepancies == []

def test_different_locations_are_not_matched():
    ledger = [
        {
            "product_id": "P001",
            "location": "Pharmacy",
            "ledger": 20,
            "is_controlled": True
        }
    ]

    counts = [
        {
            "product_id": "P001",
            "location": "Ward",
            "counted": 22
        }
    ]
    report, discrepancies = reconciliation_report(ledger, counts)
    assert report == []
    assert discrepancies == []
