from storage import open_data, save_data
from stock.batches import batches
from stock.movements import movements
from catalogue.master import list_products, create_product, update_product
from stock.receipts import receive_stock
from stock.batches import view_batches
from dispense.fefo import dispense_medication
from expiry.job import run_expiry_job, get_near_expiry_warnings
from reports.reconciliation import reconciliation_report
from bedside.verify import verify_and_administer
from controlled.handover import shift_handover
from controlled.ledger import get_ledger_balance, is_controlled


def display_menu():
    print("\n===== MEDICATION DISPENSING AND INVENTORY SYSTEM =====")
    print("1. Product Management")
    print("2. Batch and Stock Management")
    print("3. Dispense Medication")
    print("4. Bedside Verification")
    print("5. Expiry Management")
    print("6. Controlled Substance Ledger and Handover")
    print("7. Stock Reconciliation")
    print("8. Exit")


def main():
    data = open_data(batches, movements)

    fefo_data = {
        "product": data["products"],
        "batch": data["batches"],
        "medication_order": data["orders"],
        "movement": data["movements"],
        "controlled_ledger": data["ledger"]
    }
    while True:
        display_menu()

        choice = input("\nEnter your choice: ")

        if choice == "1":
            print("\n===== PRODUCT MANAGEMENT =====")
            print("1. View Products")
            print("2. Add Product")
            print("3. Update Product")

            action = input("Enter choice: ")

            if action == "1":
                result = list_products(data)

                print("\nPRODUCT LIST")
                print("-" * 115)
                print(f"{'Product ID':<12}{'Name':<18}{'Form':<13}{'Strength':<12}{'Standard Unit':<15}{'Barcodes':<25}{'Controlled Schedule':<20}")
                print("-" * 115)

                for product in result["products"]:
                    barcodes = ", ".join(product.get("barcodes", []))
                    schedule = product.get("controlled_schedule") or "none"

                    print(
                        f"{product['product_id']:<12}"
                        f"{product['name']:<18}"
                        f"{product['form']:<13}"
                        f"{product['strength']:<12}"
                        f"{product['standard_unit']:<15}"
                        f"{barcodes:<25}"
                        f"{schedule:<20}"
                    )
                print("-" * 75)

            elif action == "2":
                try:
                    product_id = input("Product ID: ")
                    name = input("Product Name: ")
                    form = input("Form (tablet/injection/syrup/other): ")
                    strength = input("Strength: ")
                    standard_unit = input("Standard Unit: ")
                    controlled_schedule = input("Controlled Schedule (none/H/H1/X): ")

                    barcode_input = input("Barcode(s), comma-separated: ")
                    symbology = input("Barcode type (GTIN-14/GS1-128/local): ")

                    barcodes = [
                        {"barcode": barcode.strip(), "symbology": symbology}
                        for barcode in barcode_input.split(",")
                    ]

                    result = create_product(
                        data,
                        product_id,
                        name,
                        form,
                        strength,
                        standard_unit,
                        controlled_schedule,
                        barcodes
                    )

                    if result["status_code"] == 201:
                        print("Product added successfully.")
                    else:
                        print("Product addition failed:", result["error"])

                except (ValueError, KeyError) as error:
                    print("Product addition failed:", error)


            elif action == "3":
                try:
                    product_id = input("Enter Product ID to update: ")

                    print("\nFields to update:")
                    print("1. Name")
                    print("2. Form")
                    print("3. Strength")
                    print("4. Controlled Schedule")
                    print("5. Standard Unit")

                    field_choice = input("Choose field: ")

                    fields = {
                        "1": "name",
                        "2": "form",
                        "3": "strength",
                        "4": "controlled_schedule",
                        "5": "standard_unit"
                    }

                    if field_choice not in fields:
                        print("Invalid field choice.")
                    else:
                        field = fields[field_choice]
                        value = input("Enter new value: ")

                        if field == "controlled_schedule" and value.strip().lower() == "none":
                            value = None

                        result = update_product(
                            data, product_id, **{field: value}
                        )

                        if result["status_code"] == 200:
                            print("Product updated successfully.")
                        else:
                            print("Product update failed:", result["error"])

                except (ValueError, KeyError) as error:
                    print("Product update failed:", error)

            else:
                print("Invalid choice.")
                    
        elif choice == "2":
            print("\n===== BATCH AND STOCK MANAGEMENT =====")
            print("1. View Batches")
            print("2. Receive Stock")

            action = input("Enter choice: ")

            if action == "1":
                print("\nBATCH AND STOCK DETAILS")
                print("-" * 85)
                print(
                    f"{'Batch ID':<10}"
                    f"{'Product ID':<12}"
                    f"{'Lot Number':<13}"
                    f"{'Expiry Date':<14}"
                    f"{'Quantity':<12}"
                    f"{'Location':<12}"
                    f"{'Status':<12}"
                )
                print("-" * 85)

                for batch in view_batches():
                    print(
                        f"{batch['batch_id']:<10}"
                        f"{batch['product_id']:<12}"
                        f"{batch['lot_number']:<13}"
                        f"{str(batch['expiry_date']):<14}"
                        f"{str(batch['quantity_on_hand']):<12}"
                        f"{batch['location']:<12}"
                        f"{batch['status']:<12}"
                    )

                print("-" * 85)

            elif action == "2":
                try:
                    product_id = input("Product ID: ")
                    lot_number = input("Lot Number: ")
                    expiry_date = input("Expiry Date (YYYY-MM-DD): ")
                    quantity = int(input("Quantity: "))
                    location = input("Location: ")

                    receive_stock(
                    data, product_id, lot_number, expiry_date,
                    quantity, location
                )
                    print("Stock received successfully.")

                except (ValueError, KeyError) as error:
                    print("Stock receipt failed:", error)

        elif choice == "3":
            try:
                order_id = input("Enter Order ID: ")
                quantity = input("Enter quantity to dispense: ")
                actor_id = input("Enter staff ID: ")

                result = dispense_medication(
                    fefo_data, order_id, quantity, actor_id
                )
                print("\nDispensing completed successfully.")
                print("Stock has been updated.")

            except (ValueError, KeyError) as error:
                print("Dispensing failed:", error)

        elif choice == "4":
            try:
                order_id = input("Order ID: ")
                patient_id = input("Patient wristband ID: ")
                barcode = input("Product barcode: ")
                dose = input("Dose: ")
                route = input("Route: ")

                result = verify_and_administer(
                    data, order_id, patient_id, barcode, dose, route
                )

                if result["status_code"] == 200:
                    print("Administration successful.")
                else:
                    print("Administration blocked:",
                          result["block_reason"])

            except (ValueError, KeyError) as error:
                print("Verification failed:", error)

        elif choice == "5":
            run_expiry_job(data)

            warnings = get_near_expiry_warnings(data)

            print("\nNEAR EXPIRY WARNINGS")
            for warning in warnings:
                print(warning)

        elif choice == "6":
            print("\n===== CONTROLLED SUBSTANCE LEDGER AND HANDOVER =====")
            print("1. View Controlled Ledger")
            print("2. Shift Handover")

            action = input("Enter choice: ")

            if action == "1":
                if not data["ledger"]:
                    print("No controlled ledger entries available.")
                else:
                    print("\nCONTROLLED SUBSTANCE LEDGER")
                    for entry in data["ledger"]:
                        print(
                            "Product:", entry["product_id"],
                            "| Location:", entry["location"],
                            "| Movement:", entry["movement_id"],
                            "| Quantity:", entry.get("quantity", "N/A"),
                            "| Running Balance:", entry["running_balance"],
                            "| Date:", entry["at"]
                        )

            elif action == "2":
                location = input("Enter location: ")

                product_ids = set()

                for batch in data["batches"]:
                    if batch["location"] == location:
                        product = next(
                            (p for p in data["products"]
                             if p["product_id"] == batch["product_id"]),
                            None
                        )

                        if is_controlled(product):
                            product_ids.add(product["product_id"])

                if not product_ids:
                    print("No controlled products found at this location.")
                else:
                    counts = []

                    for product_id in sorted(product_ids):
                        counted = int(input(
                            "Physical count for " + product_id + ": "
                        ))

                        counts.append({
                            "product_id": product_id,
                            "counted": counted
                        })

                    staff_1 = input("First staff ID: ")
                    staff_2 = input("Second staff ID: ")

                    result = shift_handover(
                        data, location, counts, staff_1, staff_2
                    )

                    if result["status_code"] == 200:
                        print("Shift handover recorded.")

                        if result["discrepancies"]:
                            print("Discrepancies found:")
                            for case in result["discrepancies"]:
                                print(case)
                        else:
                            print("No discrepancies found.")
                    else:
                        print("Handover failed:", result["error"])

            else:
                print("Invalid choice.")

        elif choice == "7":
            ledger_data = []
            latest_balances = {}

            for entry in data["ledger"]:
                key = (entry["product_id"], entry["location"])
                latest_balances[key] = entry["running_balance"]

            for key, balance in latest_balances.items():
                product_id, location = key

                product = next(
                    (p for p in data["products"]
                        if p["product_id"] == product_id),
                    None
                )

                controlled = (
                    product is not None
                    and str(product.get("controlled_schedule", "none")).lower()
                    != "none"
                )

                ledger_data.append({
                    "product_id": product_id,
                    "location": location,
                    "ledger": balance,
                    "is_controlled": controlled
                })

            if not ledger_data:
                print("No ledger records available for reconciliation.")
            else:
                physical_counts = []

                for item in ledger_data:
                    count = int(input(
                        "Physical count for "
                        + item["product_id"] + " at "
                        + item["location"] + ": "
                    ))

                    physical_counts.append({
                        "product_id": item["product_id"],
                        "location": item["location"],
                        "counted": count
                    })

                report, discrepancies = reconciliation_report(
                    ledger_data, physical_counts
                )

                print("\nRECONCILIATION REPORT")
                for item in report:
                    print(item)

                data["discrepancies"].extend(discrepancies)
                print("Discrepancies:", discrepancies)

        elif choice == "8":
            print("Exiting application...")
            save_data(data)
            break

        else:
            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    main()
