from database_storage import load_all_data

data = load_all_data()

print("\nDatabase data loaded successfully!\n")

for key, value in data.items():
    print(key, ":", len(value), "records")

print("\nProducts:")
for product in data["products"]:
    print(product["product_id"], "-", product["name"])

print("\nAll data keys:")
print(list(data.keys()))