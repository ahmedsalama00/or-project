"""Convert sample-data/v1 (optimizer-native CSVs) into the column layout the backend importer expects
(POST /api/v1/import/preview|save) and write them to sample-data/import_ready/.

Run:  python sample-data/make_import_ready.py
Upload order (codes must exist before they are referenced):
  products, machines, materials, regions  ->  routes, bom, inventory, demand, budget
"""
import csv, pathlib

SRC = pathlib.Path(__file__).parent / "v1"
DST = pathlib.Path(__file__).parent / "import_ready"
DST.mkdir(exist_ok=True)


def read(name):
    with open(SRC / name, newline="", encoding="utf-8") as f:
        rows = [r for r in f if not r.startswith("#")]
    return list(csv.DictReader(rows))


def write(name, header, rows):
    with open(DST / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header); w.writeheader(); w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


products = read("products.csv"); machines = read("machines.csv"); mats = read("raw_materials.csv"); regions = read("regions.csv")
routes = read("production_routes.csv"); bom = read("bom.csv"); demand = read("demand.csv"); budget = read("budget.csv")

write("01_products.csv", ["code", "name"], [{"code": r["product_id"], "name": r["name"]} for r in products])
write("02_machines.csv", ["code", "name", "capacity_hours"], [{"code": r["machine_id"], "name": r["name"], "capacity_hours": r["capacity_hours"]} for r in machines])
write("03_materials.csv", ["code", "name", "purchase_cost", "purchase_limit"], [{"code": r["material_id"], "name": r["name"], "purchase_cost": r["purchase_cost"], "purchase_limit": r["purchase_limit"]} for r in mats])
write("04_regions.csv", ["code", "name", "transport_capacity"], [{"code": r["region_id"], "name": r["name"], "transport_capacity": r["transport_capacity"]} for r in regions])
write("05_routes.csv", ["product_code", "machine_code", "time_per_unit", "cost_per_unit"], [{"product_code": r["product_id"], "machine_code": r["machine_id"], "time_per_unit": r["time_per_unit"], "cost_per_unit": r["cost_per_unit"]} for r in routes])
write("06_bom.csv", ["product_code", "material_code", "qty_per_unit"], [{"product_code": r["product_id"], "material_code": r["material_id"], "qty_per_unit": r["qty_per_unit"]} for r in bom])
write("07_inventory.csv", ["item_type", "item_code", "quantity"], [{"item_type": "material", "item_code": r["material_id"], "quantity": r["stock"]} for r in mats if float(r["stock"] or 0) > 0])
write("08_demand.csv", ["product_code", "region_code", "quantity", "price", "ship_cost"], [{"product_code": r["product_id"], "region_code": r["region_id"], "quantity": r["quantity"], "price": r["price"], "ship_cost": r["ship_cost"]} for r in demand])
write("09_budget.csv", ["horizon", "amount"], [{"horizon": r["horizon"], "amount": r["budget"]} for r in budget])
(DST / "README.txt").write_text(
    "SYNTHETIC sample data (not a real factory) in the backend importer format.\n"
    "Upload in numeric order via Import File (or POST /api/v1/import/save).\n"
    "Note: demand.shortage_penalty from v1 is not stored by the backend (team decision: penalty = 0).\n")
