"""
F-06 (part 2): Shift handover for controlled substances 

At each shift change, TWO DIFFERENT staff count the controlled stock at a location.
Each count is compared with the ledger balance. Any difference opens a discrepancy case.

"""

import uuid
from controlled.ledger import (get_ledger_balance, find_product, is_controlled, now_local)
from dataclasses import dataclass

@dataclass
class DiscrepancyCase:
    case_id: str
    product_id: str
    location: str
    expected: int
    counted: int
    variance: int
    status: str
    opened_at: str
    staff_1: str
    staff_2: str

    def to_dict(self):
        return {
            "case_id": self.case_id,
            "product_id": self.product_id,
            "location": self.location,
            "expected": self.expected,
            "counted": self.counted,
            "variance": self.variance,
            "status": self.status,
            "opened_at": self.opened_at,
            "staff_1": self.staff_1,
            "staff_2": self.staff_2,
        }

def _error(message):
    return {"status_code": 422, "error": message}


def shift_handover(data, location, counts, staff_1, staff_2, at=None):
    """
    location: e.g. "WARD-3"
    counts:   [{"product_id": "P-MORPH-10", "counted": 18}, ]
    staff_1, staff_2: IDs of the two people counting

    """
    at = at or now_local().isoformat()

    # R-04: two DIFFERENT staff members are required (T-04)
    s1 = (staff_1 or "").strip()
    s2 = (staff_2 or "").strip()
    if not s1 or not s2:
        return _error("two staff members are required")
    if s1 == s2:
        return _error("same person for both staff")

    if not counts:
        return _error("no counts given")

    # Validate every count BEFORE saving anything (all or nothing)
    for c in counts:
        product = find_product(data, c.get("product_id"))
        if not is_controlled(product):
            return _error(f"{c.get('product_id')} is not a controlled product")
        if c.get("counted") is None or c["counted"] < 0:
            return _error(f"invalid count for {c['product_id']}")

    # Compare each count with the ledger
    discrepancies = []
    for c in counts:
        expected = get_ledger_balance(data, c["product_id"], location)
        variance = c["counted"] - expected

        # R-05: any variance other than zero opens a case (T-05, TS-02)
        if variance != 0:
            case = DiscrepancyCase(
            case_id=str(uuid.uuid4()),
            product_id=c["product_id"],
            location=location,
            expected=expected,
            counted=c["counted"],
            variance=variance,
            status="open",
            opened_at=at,
            staff_1=s1,
            staff_2=s2,
        ).to_dict()
            data.setdefault("discrepancies", []).append(case)
            discrepancies.append(case)

    data.setdefault("handovers", []).append({
        "handover_id": str(uuid.uuid4()),
        "location": location,
        "counts": counts,
        "staff_1": s1,
        "staff_2": s2,
        "at": at,
        "discrepancy_count": len(discrepancies),
    })

    return {"status_code": 200, "discrepancies": discrepancies}

