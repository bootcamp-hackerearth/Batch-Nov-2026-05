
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
    while True:
        display_menu()

        choice = input("\nEnter your choice: ")

        if choice == "1":
            print("Product Management")

        elif choice == "2":
            print("Batch and Stock Management")

        elif choice == "3":
            print("Dispense Medication")

        elif choice == "4":
            print("Bedside Verification")

        elif choice == "5":
            print("Expiry Management")

        elif choice == "6":
            print("Controlled Substance Ledger and Handover")

        elif choice == "7":
            print("Stock Reconciliation")

        elif choice == "8":
            print("Exiting application...")
            break

        else:
            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    main()
