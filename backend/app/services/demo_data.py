"""SYNTHETIC demo factory (not real factory data). Used by `seed/seed_sample_factory.py` and by
POST /api/v1/factories/{id}/demo-data (the onboarding 'Load demo data' button).

Units: capacity in machine-hours per week, costs/prices in the factory currency, quantities in units / kg.
Upload order matters: parents (products, machines, materials, regions) before rows that reference their codes.
"""
DEMO_FACTORY_NAME = "Demo Factory (synthetic)"
ENTITY_ORDER = ["products", "machines", "materials", "regions", "resources", "routes", "bom", "resource_usage", "inventory", "demand", "budget"]

DATA = [
    ("products", [
        {"code": "P1", "name": "Chair", "unit": "piece"},
        {"code": "P2", "name": "Table", "unit": "piece"},
        {"code": "P3", "name": "Shelf", "unit": "piece"},
    ]),
    ("machines", [
        {"code": "M1", "name": "Cutter", "capacity_hours": 40},
        {"code": "M2", "name": "Assembler", "capacity_hours": 35},
        {"code": "M3", "name": "Painter", "capacity_hours": 30},
    ]),
    ("materials", [
        {"code": "W1", "name": "Wood", "unit": "board", "purchase_cost": 10, "purchase_limit": 1000},
        {"code": "S1", "name": "Steel", "unit": "kg", "purchase_cost": 15, "purchase_limit": 500},
        {"code": "F1", "name": "Fabric", "unit": "m", "purchase_cost": 5, "purchase_limit": 800},
    ]),
    ("regions", [
        {"code": "R1", "name": "Cairo", "transport_capacity": 500},
        {"code": "R2", "name": "Alexandria", "transport_capacity": 400},
    ]),
    ("routes", [
        {"product_code": "P1", "machine_code": "M1", "time_per_unit": 0.5, "cost_per_unit": 2},
        {"product_code": "P1", "machine_code": "M2", "time_per_unit": 0.4, "cost_per_unit": 3},
        {"product_code": "P2", "machine_code": "M1", "time_per_unit": 0.8, "cost_per_unit": 4},
        {"product_code": "P2", "machine_code": "M3", "time_per_unit": 0.6, "cost_per_unit": 3},
        {"product_code": "P3", "machine_code": "M2", "time_per_unit": 0.5, "cost_per_unit": 2},
        {"product_code": "P3", "machine_code": "M3", "time_per_unit": 0.3, "cost_per_unit": 2},
    ]),
    ("bom", [
        {"product_code": "P1", "material_code": "W1", "qty_per_unit": 2},
        {"product_code": "P1", "material_code": "F1", "qty_per_unit": 1},
        {"product_code": "P2", "material_code": "W1", "qty_per_unit": 4},
        {"product_code": "P2", "material_code": "S1", "qty_per_unit": 1},
        {"product_code": "P3", "material_code": "W1", "qty_per_unit": 3},
        {"product_code": "P3", "material_code": "S1", "qty_per_unit": 1},
    ]),
    ("inventory", [
        {"item_type": "product", "item_code": "P1", "quantity": 10},
        {"item_type": "material", "item_code": "W1", "quantity": 100},
    ]),
    ("demand", [
        {"product_code": "P1", "region_code": "R1", "quantity": 50, "price": 120, "ship_cost": 5},
        {"product_code": "P2", "region_code": "R1", "quantity": 30, "price": 300, "ship_cost": 8},
        {"product_code": "P3", "region_code": "R2", "quantity": 40, "price": 150, "ship_cost": 6},
    ]),
    ("budget", [
        {"horizon": "week", "amount": 500000},
    ]),
]


def dataset_for(industry: str | None) -> list:
    """The example dataset for a workspace: the industry profile's documented synthetic data, or the generic furniture demo."""
    from app import industries
    p = industries.get(industry)
    return industries.demo_rows(p) if p else DATA


def load_into(db, factory_id, replace: bool = False, industry: str | None = None) -> dict:
    """Insert the demo tables into an existing factory. Returns {inserted: {entity: n}, errors: [...]}."""
    from app.services import data_service
    data = dataset_for(industry)
    if replace:
        for entity in reversed(ENTITY_ORDER):          # children first
            data_service.clear_rows(db, factory_id, entity)
    inserted, errors = {}, []
    for entity, rows in data:
        out = data_service.save_rows(db, factory_id, entity, rows)
        inserted[entity] = out["inserted"]
        if out["errors"]:
            errors.append({"entity": entity, "errors": out["errors"]})
            break
    return {"inserted": inserted, "errors": errors}
