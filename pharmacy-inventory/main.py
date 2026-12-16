
from database_storage import (
    load_all_data,
    database_transaction,
    save_product_data,
    save_batch_data,
    save_movement_data,
    save_order_data,
    save_administration_data,
    save_ledger_data,
    save_handover_data,
    save_discrepancy_data,
)

from stock.batches import BatchManager
from stock.movements import StockMovementManager
from stock.receipts import StockReceiptService
from catalogue.services import ProductCatalog
from dispense.fefo import DispensingManager
from bedside.verify import BedsideVerificationService
from expiry.job import ExpiryManagementService
from controlled.ledger import ControlledDrugLedger
from controlled.handover import ControlledDrugHandoverService
from reports.reconciliation import ReconciliationService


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


def save_all_data(data):
    with database_transaction() as session:

        for product in data["products"]:
            save_product_data(
                product,
                data["barcode_mappings"],
                session
            )

        for batch in data["batches"]:
            save_batch_data(batch, session)

        for order in data["orders"]:
            save_order_data(order, session)

        for movement in data["movements"]:
            save_movement_data(movement, session)

        for administration in data["administrations"]:
            save_administration_data(administration, session)

        for entry in data["ledger"]:
            save_ledger_data(entry, session)

        for handover in data["handovers"]:
            save_handover_data(handover, session)

        for discrepancy in data["discrepancies"]:
            save_discrepancy_data(discrepancy, session)


def main():

    data = load_all_data()

    for product in data["products"]:
        product["barcodes"] = [
            mapping["barcode"]
            for mapping in data["barcode_mappings"]
            if mapping["product_id"] == product["product_id"]
        ]

    product_catalog = ProductCatalog(data)

    batch_manager = BatchManager(data["batches"])

    movement_manager = StockMovementManager(
        data["batches"],
        data["movements"]
    )

    ledger_service = ControlledDrugLedger()

    receipt_service = StockReceiptService(
        batch_manager,
        movement_manager,
        ledger_service
    )

    dispensing_service = DispensingManager({
        "product": data["products"],
        "batch": data["batches"],
        "medication_order": data["orders"],
        "movement": data["movements"],
        "controlled_ledger": data["ledger"]
    })

    bedside_service = BedsideVerificationService()

    expiry_service = ExpiryManagementService()

    handover_service = ControlledDrugHandoverService(
        ledger_service
    )

    reconciliation_service = ReconciliationService()

    while True:

        display_menu()

        choice = input("\nEnter your choice: ")

        # 1. PRODUCT MANAGEMENT

        if choice == "1":

            print("\n===== PRODUCT MANAGEMENT =====")
            print("1. View Products")
            print("2. Add Product")
            print("3. Update Product")

            action = input("Enter choice: ")

            if action == "1":

                result = product_catalog.list_products()

                print("\nPRODUCT LIST")
                print("-" * 115)

                print(
                    f"{'Product ID':<12}"
                    f"{'Name':<18}"
                    f"{'Form':<13}"
                    f"{'Strength':<12}"
                    f"{'Standard Unit':<15}"
                    f"{'Barcodes':<25}"
                    f"{'Controlled Schedule':<20}"
                )

                print("-" * 115)

                for product in result["products"]:

                    barcodes = ", ".join(
                        product.get("barcodes", [])
                    )

                    schedule = (
                        product.get("controlled_schedule") or "none"
                    )

                    print(
                        f"{product['product_id']:<12}"
                        f"{product['name']:<18}"
                        f"{product['form']:<13}"
                        f"{product['strength']:<12}"
                        f"{product['standard_unit']:<15}"
                        f"{barcodes:<25}"
                        f"{schedule:<20}"
                    )

                print("-" * 115)

            elif action == "2":

                try:

                    product_id = input("Product ID: ")
                    name = input("Product Name: ")

                    form = input(
                        "Form (tablet/injection/syrup/other): "
                    )

                    strength = input("Strength: ")
                    standard_unit = input("Standard Unit: ")

                    controlled_schedule = input(
                        "Controlled Schedule (none/H/H1/X): "
                    )

                    if controlled_schedule.strip().lower() == "none":
                        controlled_schedule = None

                    barcode_input = input(
                        "Barcode(s), comma-separated: "
                    )

                    symbology = input(
                        "Barcode type (GTIN-14/GS1-128/local): "
                    )

                    barcodes = []

                    if barcode_input.strip():

                        barcodes = [
                            {
                                "barcode": barcode.strip(),
                                "symbology": symbology
                            }
                            for barcode in barcode_input.split(",")
                        ]

                    result = product_catalog.create_product(
                        product_id,
                        name,
                        form,
                        strength,
                        standard_unit,
                        controlled_schedule,
                        barcodes
                    )

                    if result["status_code"] == 201:

                        save_all_data(data)
                        print("Product added successfully.")

                    else:

                        print(
                            "Product addition failed:",
                            result["error"]
                        )

                except (ValueError, KeyError) as error:

                    print("Product addition failed:", error)

                except Exception as error:

                    print("Database save failed:", error)

            elif action == "3":

                try:

                    product_id = input(
                        "Enter Product ID to update: "
                    )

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

                        if (
                            field == "controlled_schedule"
                            and value.strip().lower() == "none"
                        ):
                            value = None

                        result = product_catalog.update_product(
                            product_id,
                            **{field: value}
                        )

                        if result["status_code"] == 200:

                            with database_transaction() as session:
                                save_product_data(
                                    result["product"],
                                    data["barcode_mappings"],
                                    session
                                )

                            print("Product updated successfully.")

                        else:

                            print(
                                "Product update failed:",
                                result["error"]
                            )

                except (ValueError, KeyError) as error:

                    print("Product update failed:", error)

                except Exception as error:

                    print("Database save failed:", error)

            else:

                print("Invalid choice.")

        # 2. BATCH AND STOCK MANAGEMENT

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

                for batch in batch_manager.view_batches():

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

                    expiry_date = input(
                        "Expiry Date (YYYY-MM-DD): "
                    )

                    quantity = int(input("Quantity: "))
                    location = input("Location: ")

                    batch_count = len(data["batches"])
                    movement_count = len(data["movements"])
                    ledger_count = len(data["ledger"])

                    receipt_service.receive_stock(
                        data,
                        product_id,
                        lot_number,
                        expiry_date,
                        quantity,
                        location
                    )

                    new_batches = data["batches"][batch_count:]
                    new_movements = data["movements"][movement_count:]
                    new_ledger_entries = data["ledger"][ledger_count:]

                    with database_transaction() as session:

                        for batch in new_batches:
                            save_batch_data(batch, session)

                        for movement in new_movements:
                            save_movement_data(movement, session)

                        for entry in new_ledger_entries:
                            save_ledger_data(entry, session)

                    print("Stock received successfully.")

                except (ValueError, KeyError) as error:

                    print("Stock receipt failed:", error)

                except Exception as error:

                    print("Stock receipt or database save failed:", error)

            else:

                print("Invalid choice.")

        # 3. DISPENSE MEDICATION

        elif choice == "3":

            try:

                order_id = input("Enter Order ID: ")

                quantity = input(
                    "Enter quantity to dispense: "
                )

                actor_id = input("Enter staff ID: ")

                result = dispensing_service.dispense_medication(
                    order_id,
                    quantity,
                    actor_id
                )

                save_all_data(data)

                print("\nDispensing completed successfully.")
                print("Stock has been updated.")

                print("Movement records:")

                for movement in result:
                    print(movement)

            except (ValueError, KeyError) as error:

                print("Dispensing failed:", error)

            except Exception as error:

                print("Dispensing or database save failed:", error)

        # 4. BEDSIDE VERIFICATION

        elif choice == "4":

            try:

                order_id = input("Order ID: ")

                patient_id = input(
                    "Patient wristband ID: "
                )

                barcode = input("Product barcode: ")
                dose = input("Dose: ")
                route = input("Route: ")

                result = bedside_service.verify_and_administer(
                    data,
                    order_id,
                    patient_id,
                    barcode,
                    dose,
                    route
                )

                save_all_data(data)

                if result["status_code"] == 200:

                    print("Administration successful.")

                else:

                    print(
                        "Administration blocked:",
                        result["block_reason"]
                    )

            except (ValueError, KeyError) as error:

                print("Verification failed:", error)

            except Exception as error:

                print("Verification or database save failed:", error)

        # 5. EXPIRY MANAGEMENT

        elif choice == "5":

            try:

                result = expiry_service.run_expiry_job(data)

                save_all_data(data)

                print("\nEXPIRY JOB SUMMARY")

                print("Status:", result["result"])
                print("Run date:", result["run_date"])

                print("Quarantined batches:")
                print(result["quarantined"])

                print("Near-expiry batches:")
                print(result["near_expiry"])

                warnings = expiry_service.get_near_expiry_warnings(
                    data
                )

                print("\nNEAR EXPIRY WARNINGS")

                if warnings:

                    for warning in warnings:
                        print(warning)

                else:

                    print("No near-expiry batches found.")

            except (ValueError, KeyError) as error:

                print("Expiry management failed:", error)

            except Exception as error:

                print("Expiry management or database save failed:", error)

        # 6. CONTROLLED SUBSTANCE LEDGER AND HANDOVER

        elif choice == "6":

            print(
                "\n===== CONTROLLED SUBSTANCE "
                "LEDGER AND HANDOVER ====="
            )

            print("1. View Controlled Ledger")
            print("2. Shift Handover")

            action = input("Enter choice: ")

            if action == "1":

                if not data["ledger"]:

                    print(
                        "No controlled ledger entries available."
                    )

                else:

                    print("\nCONTROLLED SUBSTANCE LEDGER")

                    for entry in data["ledger"]:

                        print(
                            "Product:", entry["product_id"],
                            "| Location:", entry["location"],
                            "| Movement:", entry["movement_id"],
                            "| Quantity:", entry.get("quantity", "N/A"),
                            "| Running Balance:",
                            entry["running_balance"],
                            "| Date:", entry["at"]
                        )

            elif action == "2":

                try:

                    location = input("Enter location: ")

                    product_ids = set()

                    for batch in data["batches"]:

                        if batch["location"] == location:

                            product = ledger_service.find_product(
                                data,
                                batch["product_id"]
                            )

                            if ledger_service.is_controlled(product):

                                product_ids.add(
                                    product["product_id"]
                                )

                    if not product_ids:

                        print(
                            "No controlled products found at this location."
                        )

                    else:

                        counts = []

                        for product_id in sorted(product_ids):

                            counted = int(
                                input(
                                    "Physical count for "
                                    + product_id + ": "
                                )
                            )

                            counts.append({
                                "product_id": product_id,
                                "counted": counted
                            })

                        staff_1 = input("First staff ID: ")
                        staff_2 = input("Second staff ID: ")

                        result = handover_service.shift_handover(
                            data,
                            location,
                            counts,
                            staff_1,
                            staff_2
                        )

                        if result["status_code"] == 200:

                            save_all_data(data)

                            print("Shift handover recorded.")

                            if result["discrepancies"]:

                                print("Discrepancies found:")

                                for case in result["discrepancies"]:
                                    print(case)

                            else:

                                print("No discrepancies found.")

                        else:

                            print(
                                "Handover failed:",
                                result["error"]
                            )

                except (ValueError, KeyError) as error:

                    print("Handover failed:", error)

                except Exception as error:

                    print("Handover or database save failed:", error)

            else:

                print("Invalid choice.")

        # 7. STOCK RECONCILIATION

        elif choice == "7":

            try:

                ledger_data = []
                latest_balances = {}

                for entry in data["ledger"]:

                    key = (
                        entry["product_id"],
                        entry["location"]
                    )

                    latest_balances[key] = entry["running_balance"]

                for key, balance in latest_balances.items():

                    product_id, location = key

                    product = ledger_service.find_product(
                        data,
                        product_id
                    )

                    controlled = ledger_service.is_controlled(product)

                    ledger_data.append({
                        "product_id": product_id,
                        "location": location,
                        "ledger": balance,
                        "is_controlled": controlled
                    })

                if not ledger_data:

                    print(
                        "No ledger records available for reconciliation."
                    )

                else:

                    physical_counts = []

                    for item in ledger_data:

                        count = int(
                            input(
                                "Physical count for "
                                + item["product_id"]
                                + " at "
                                + item["location"]
                                + ": "
                            )
                        )

                        physical_counts.append({
                            "product_id": item["product_id"],
                            "location": item["location"],
                            "counted": count
                        })

                    report, discrepancies = (
                        reconciliation_service.reconciliation_report(
                            ledger_data,
                            physical_counts
                        )
                    )

                    print("\nRECONCILIATION REPORT")

                    for item in report:
                        print(item)

                    data["discrepancies"].extend(discrepancies)

                    save_all_data(data)

                    print("\nDiscrepancies:")
                    print(discrepancies)

            except (ValueError, KeyError) as error:

                print("Reconciliation failed:", error)

            except Exception as error:

                print("Reconciliation or database save failed:", error)

        # 8. EXIT

        elif choice == "8":

            print("Exiting application...")
            break

        else:

            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    main()
