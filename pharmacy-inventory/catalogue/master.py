"""
F-01: Product master (HC-CP-05)

Stores each product with product_id, name, form (tablet, injection, syrup,
other), strength, controlled_schedule (nullable), standard_unit, and barcode
mappings (barcode, product_id, symbology such as GTIN-14, GS1-128, local).
"""

VALID_FORMS = {"tablet", "injection", "syrup", "other"}
VALID_SYMBOLOGIES = {"GTIN-14", "GS1-128", "local"}
UPDATABLE_FIELDS = {"name", "form", "strength", "controlled_schedule", "standard_unit"}


# Finds and returns a product using its product ID

def find_product(data, product_id):
    for product in data.get("products", []):
        if product["product_id"] == product_id:
            return product
    return None

# Finds and returns a barcode mapping using its barcode
def find_barcode_mapping(data, barcode):
    for mapping in data.get("barcode_mappings", []):
        if mapping["barcode"] == barcode:
            return mapping
    return None

# Finds a product using its barcode from mappings or product records
def find_product_by_barcode(data, barcode):
    mapping = find_barcode_mapping(data, barcode)
    if mapping is not None:
        return find_product(data, mapping["product_id"])
    for product in data.get("products", []):
        if barcode in product.get("barcodes", []):
            return product
    return None

# Checks whether a value is a non-empty string
def _is_non_empty_str(value):
    return isinstance(value, str) and bool(value.strip())

# Converts barcode inputs into a standard list of barcode and symbology pairs
def _normalize_barcode_entries(barcodes):
    """Normalize barcode inputs into a list of (barcode, symbology) tuples."""
    if barcodes is None:
        return []
    entries = []
    for item in barcodes:
        if isinstance(item, str):
            entries.append((item, "local"))
        elif isinstance(item, dict):
            entries.append((item.get("barcode"), item.get("symbology", "local")))
        else:
            return None
    return entries


# ---------- product master operations ----------
# Creates a new product after validating its details and barcode mappings
def create_product(data, product_id, name, form, strength, standard_unit,
                   controlled_schedule=None, barcodes=None):
    """
    Register a new product in data["products"] and optional barcode mappings.

    Returns:
        {"status_code": 201, "result": "created", "product": ...}
        {"status_code": 400, "result": "error", "error": ...}
        {"status_code": 409, "result": "error", "error": ...}
    """
    required = {
        "product_id": product_id,
        "name": name,
        "form": form,
        "strength": strength,
        "standard_unit": standard_unit,
    }
    for field, value in required.items():
        if not _is_non_empty_str(value):
            return {"status_code": 400, "result": "error", "error": f"invalid {field}"}

    normalized_form = form.strip().lower()
    if normalized_form not in VALID_FORMS:
        return {"status_code": 400, "result": "error", "error": "invalid form"}

    if find_product(data, product_id) is not None:
        return {"status_code": 409, "result": "error", "error": "duplicate product_id"}

    entries = _normalize_barcode_entries(barcodes)
    if entries is None:
        return {"status_code": 400, "result": "error", "error": "invalid barcodes"}

    seen = set()
    for barcode, symbology in entries:
        if not _is_non_empty_str(barcode):
            return {"status_code": 400, "result": "error", "error": "invalid barcode"}
        if symbology not in VALID_SYMBOLOGIES:
            return {"status_code": 400, "result": "error", "error": "invalid symbology"}
        if barcode in seen or find_product_by_barcode(data, barcode) is not None:
            return {"status_code": 409, "result": "error", "error": "duplicate barcode"}
        seen.add(barcode)

    product = {
        "product_id": product_id.strip(),
        "name": name.strip(),
        "form": normalized_form,
        "strength": strength.strip(),
        "barcodes": [b for b, _ in entries],
        "controlled_schedule": controlled_schedule,
        "standard_unit": standard_unit.strip(),
    }
    data.setdefault("products", []).append(product)

    mappings = data.setdefault("barcode_mappings", [])
    for barcode, symbology in entries:
        mappings.append({
            "barcode": barcode,
            "product_id": product["product_id"],
            "symbology": symbology,
        })

    return {"status_code": 201, "result": "created", "product": product}

# Retrieves a product by ID and returns a success or not-found response
def get_product(data, product_id):
    """Fetch a product by product_id."""
    product = find_product(data, product_id)
    if product is None:
        return {"status_code": 404, "result": "error", "error": "product not found"}
    return {"status_code": 200, "result": "ok", "product": product}

# Returns all products with optional form and controlled-status filters
def list_products(data, form=None, controlled_only=False):
    """List products, optionally filtered by form or controlled status."""
    products = data.get("products", [])
    if form is not None:
        normalized_form = form.strip().lower()
        if normalized_form not in VALID_FORMS:
            return {"status_code": 400, "result": "error", "error": "invalid form"}
        products = [p for p in products if p.get("form") == normalized_form]
    if controlled_only:
        products = [p for p in products if p.get("controlled_schedule") is not None]
    return {"status_code": 200, "result": "ok", "products": list(products)}

# Updates allowed fields of an existing product after validating the values
def update_product(data, product_id, **fields):
    """Update mutable fields on an existing product."""
    product = find_product(data, product_id)
    if product is None:
        return {"status_code": 404, "result": "error", "error": "product not found"}

    unknown = set(fields) - UPDATABLE_FIELDS
    if unknown:
        return {"status_code": 400, "result": "error", "error": "invalid field"}

    updates = {}
    for field, value in fields.items():
        if field == "controlled_schedule":
            updates[field] = value
            continue
        if not _is_non_empty_str(value):
            return {"status_code": 400, "result": "error", "error": f"invalid {field}"}
        if field == "form":
            normalized_form = value.strip().lower()
            if normalized_form not in VALID_FORMS:
                return {"status_code": 400, "result": "error", "error": "invalid form"}
            updates[field] = normalized_form
        else:
            updates[field] = value.strip()

    product.update(updates)
    return {"status_code": 200, "result": "updated", "product": product}


def delete_product(data, product_id):
    """Delete a product and its associated barcode mappings."""

    product = find_product(data, product_id)

    if product is None:
        return {
            "status_code": 404,
            "result": "error",
            "error": "product not found"
        }

    data["products"].remove(product)

    data["barcode_mappings"] = [
        mapping
        for mapping in data.get("barcode_mappings", [])
        if mapping["product_id"] != product_id
    ]

    return {
        "status_code": 200,
        "result": "deleted",
        "product_id": product_id
    }

def add_barcode(data, product_id, barcode, symbology="local"):
    """Map a barcode with symbology to an existing product."""
    product = find_product(data, product_id)
    if product is None:
        return {"status_code": 404, "result": "error", "error": "product not found"}

    if not _is_non_empty_str(barcode):
        return {"status_code": 400, "result": "error", "error": "invalid barcode"}

    if symbology not in VALID_SYMBOLOGIES:
        return {"status_code": 400, "result": "error", "error": "invalid symbology"}

    if find_product_by_barcode(data, barcode) is not None:
        return {"status_code": 409, "result": "error", "error": "duplicate barcode"}

    mapping = {
        "barcode": barcode,
        "product_id": product_id,
        "symbology": symbology,
    }
    data.setdefault("barcode_mappings", []).append(mapping)
    product.setdefault("barcodes", []).append(barcode)

    return {"status_code": 201, "result": "created", "mapping": mapping}

# Adds a new barcode mapping to an existing product after validation
def lookup_by_barcode(data, barcode):
    """Resolve a barcode to its product and mapping metadata."""
    product = find_product_by_barcode(data, barcode)
    if product is None:
        return {"status_code": 404, "result": "error", "error": "unknown barcode"}
    mapping = find_barcode_mapping(data, barcode)
    return {
        "status_code": 200,
        "result": "ok",
        "product": product,
        "mapping": mapping,
    }
