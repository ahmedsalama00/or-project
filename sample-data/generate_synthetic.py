"""Generate the SYNTHETIC pilot-factory dataset (not real factory data).
Assumptions are listed in sample-data/assumptions.md. Fixed seed -> reproducible.
Usage:  python sample-data/generate_synthetic.py  [--out sample-data/v1] [--infeasible]
"""
import argparse, csv, json, os, random

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "v1"))
ap.add_argument("--infeasible", action="store_true", help="demand far above capacity (for INFEASIBLE tests)")
args = ap.parse_args()
random.seed(42)
os.makedirs(args.out, exist_ok=True)
NOTE = "# Synthetic — not real factory data (see assumptions.md)"

products = [("A", "Steel bracket", "unit"), ("B", "Aluminium frame", "unit"), ("C", "Plastic housing", "unit")]
machines = [("M1", "Press line", 160), ("M2", "Lathe", 120), ("M3", "Packing", 140)]            # A2: hours/week
materials = [("K1", "Steel sheet", "kg", 500, 20, 1000), ("K2", "Aluminium bar", "kg", 200, 35, 800), ("K3", "Plastic granules", "kg", 0, 12, 600)]
regions = [("CAI", "Cairo", 400), ("ALX", "Alexandria", 200)]
routes = [("A", "M1", 0.50, 30), ("A", "M2", 0.70, 36), ("A", "M3", 0.20, 8),
          ("B", "M1", 0.60, 34), ("B", "M3", 0.25, 9),
          ("C", "M2", 0.40, 22), ("C", "M3", 0.15, 6)]
bom = [("A", "K1", 1.2), ("B", "K2", 0.9), ("B", "K1", 0.3), ("C", "K3", 0.6)]
mult = 6 if args.infeasible else 1
demand = [("A", "CAI", 300 * mult, 120, 5, 15), ("A", "ALX", 150 * mult, 118, 9, 15),
          ("B", "CAI", 200 * mult, 150, 5, 20), ("B", "ALX", 100 * mult, 149, 9, 20),
          ("C", "CAI", 120 * mult, 60, 4, 8), ("C", "ALX", 30 * mult, 60, 7, 8)]
budget = 500000


def w(name, header, rows):
    with open(os.path.join(args.out, name), "w", newline="", encoding="utf-8") as f:
        f.write(NOTE + "\n"); cw = csv.writer(f); cw.writerow(header); cw.writerows(rows)

w("products.csv", ["product_id", "name", "unit"], products)
w("machines.csv", ["machine_id", "name", "capacity_hours"], machines)
w("raw_materials.csv", ["material_id", "name", "unit", "stock", "purchase_cost", "purchase_limit"], materials)
w("regions.csv", ["region_id", "name", "transport_capacity"], regions)
w("production_routes.csv", ["product_id", "machine_id", "time_per_unit", "cost_per_unit"], routes)
w("bom.csv", ["product_id", "material_id", "qty_per_unit"], bom)
w("demand.csv", ["product_id", "region_id", "quantity", "price", "ship_cost", "shortage_penalty"], demand)
w("budget.csv", ["horizon", "budget", "currency"], [("week", budget, "EGP")])

payload = {
    "template": "maximize_profit_v1", "currency": "EGP", "horizon_label": "week",
    "demand_policy": "must_fulfil" if args.infeasible else "shortage_allowed", "cost_convention": "conversion_only",
    "products": [{"id": p, "name": n, "unit": u} for p, n, u in products],
    "machines": [{"id": m, "name": n, "capacity_hours": c} for m, n, c in machines],
    "materials": [{"id": k, "name": n, "unit": u, "stock": s, "purchase_cost": c, "purchase_limit": l} for k, n, u, s, c, l in materials],
    "regions": [{"id": r, "name": n, "transport_capacity": c} for r, n, c in regions],
    "production": [{"product": p, "machine": m, "time_per_unit": t, "cost_per_unit": c} for p, m, t, c in routes],
    "bom": [{"product": p, "material": k, "qty_per_unit": q} for p, k, q in bom],
    "demand": [{"product": p, "region": r, "quantity": q, "price": pr, "ship_cost": s, "shortage_penalty": pen} for p, r, q, pr, s, pen in demand],
    "budget": budget, "time_limit_seconds": 30,
}
json.dump(payload, open(os.path.join(args.out, "payload.json"), "w"), indent=2)
print("written to", args.out)
