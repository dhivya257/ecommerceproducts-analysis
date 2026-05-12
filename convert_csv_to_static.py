import csv

# Read the CSV file
csv_path = "ecommerce_product_analysis.csv"
rows_data = []

with open(csv_path, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for row in reader:
        rows_data.append(row)

print(f"Loaded {len(rows_data)} rows from CSV")

# Generate Python code for static_data.py
output = "rows = [\n"
for i, row in enumerate(rows_data):
    output += "    {\n"
    for key, value in row.items():
        # Escape quotes in values
        value = str(value).replace('\\', '\\\\').replace('"', '\\"')
        output += f'        "{key}": "{value}",\n'
    output += "    },\n"
    
    # Print progress every 50 rows
    if (i + 1) % 50 == 0:
        print(f"Generated {i + 1} rows...")

output += "]\n"

# Write to static_data.py
with open("static_data.py", "w", encoding='utf-8') as f:
    f.write(output)

print(f"Successfully wrote all {len(rows_data)} rows to static_data.py")
