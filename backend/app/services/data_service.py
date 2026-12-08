import uuid
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import select

from app.models.factory import Product, Machine
from app.models.planning import (
    RawMaterial, DeliveryRegion, ProductionRoute, BillOfMaterial,
    InventoryBalance, CustomerOrder, Budget, SharedResource, ResourceUsage,
)
from app.schemas.factory_data import (
    ProductRow, MachineRow, MaterialRow, RegionRow, RouteRow,
    BomRow, InventoryRow, DemandRow, BudgetRow, ResourceRow, ResourceUsageRow,
)

ENTITIES = {
    "products": (ProductRow, Product),
    "machines": (MachineRow, Machine),
    "materials": (MaterialRow, RawMaterial),
    "regions": (RegionRow, DeliveryRegion),
    "routes": (RouteRow, ProductionRoute),
    "bom": (BomRow, BillOfMaterial),
    "inventory": (InventoryRow, InventoryBalance),
    "demand": (DemandRow, CustomerOrder),
    "resources": (ResourceRow, SharedResource),
    "resource_usage": (ResourceUsageRow, ResourceUsage),
    "budget": (BudgetRow, Budget),
}

# (code field in the file, id column in the table, entity that holds the code)
REFS = {
    "routes": [("product_code", "product_id", "products"),
               ("machine_code", "machine_id", "machines")],
    "bom": [("product_code", "product_id", "products"),
            ("material_code", "material_id", "materials")],
    "demand": [("product_code", "product_id", "products"),
               ("region_code", "region_id", "regions")],
    "resource_usage": [("product_code", "product_id", "products"),
                       ("resource_code", "resource_id", "resources")],
}


def _codes(db, factory_id, entity):
    _, model = ENTITIES[entity]
    items = db.scalars(select(model).where(model.factory_id == factory_id)).all()
    return {i.code: i.id for i in items}


def save_rows(db, factory_id, entity_type, rows):
    schema, model = ENTITIES[entity_type]
    cache = {}

    def lookup(name):
        if name not in cache:
            cache[name] = _codes(db, factory_id, name)
        return cache[name]

    valid, errors = [], []

    for i, row in enumerate(rows, start=1):
        try:
            item = schema.model_validate(row)
        except ValidationError as exc:
            for err in exc.errors():
                errors.append({
                    "row": i,
                    "field": ".".join(str(x) for x in err["loc"]),
                    "issue": err["msg"],
                })
            continue

        data = item.model_dump()
        refs = REFS.get(entity_type, [])
        if entity_type == "inventory":
            target = "products" if data["item_type"] == "product" else "materials"
            refs = [("item_code", "item_id", target)]

        ok = True
        for code_field, id_field, target in refs:
            code = data.pop(code_field)
            found = lookup(target).get(code)
            if found is None:
                errors.append({"row": i, "field": code_field,
                               "issue": f"unknown code '{code}'"})
                ok = False
            else:
                data[id_field] = found
        if ok:
            valid.append(data)

    if errors:
        return {"inserted": 0, "errors": errors}

    has_factory = hasattr(model, "factory_id")
    for data in valid:
        if has_factory:
            data["factory_id"] = factory_id
        db.add(model(**data))
    db.commit()
    return {"inserted": len(valid), "errors": []}


def _to_dict(obj):
    out = {}
    for col in obj.__table__.columns:
        value = getattr(obj, col.name)
        if isinstance(value, Decimal):
            value = float(value)
        elif isinstance(value, uuid.UUID):
            value = str(value)
        out[col.name] = value
    return out


def list_rows(db, factory_id, entity):
    _, model = ENTITIES[entity]
    if hasattr(model, "factory_id"):
        stmt = select(model).where(model.factory_id == factory_id)
    else:
        stmt = (select(model)
                .join(Product, Product.id == model.product_id)
                .where(Product.factory_id == factory_id))
    return [_to_dict(i) for i in db.scalars(stmt).all()]


# ---- additions for the integrated system (list_rows / save_rows above are unchanged) ----

def entity_schemas() -> dict:
    """JSON description of every entity row schema (for frontend forms + import templates)."""
    out = {}
    for name, (schema, _model) in ENTITIES.items():
        js = schema.model_json_schema()
        fields = []
        for fname, spec in js.get("properties", {}).items():
            rule = {k: spec[k] for k in ("minimum", "exclusiveMinimum", "minLength", "enum") if k in spec}
            fields.append({"name": fname, "type": spec.get("type", "string"), "required": fname in js.get("required", []), "rule": rule})
        out[name] = {"fields": fields, "references": [c for c, _i, _t in REFS.get(name, [])] + (["item_code"] if name == "inventory" else [])}
    return out


def _scoped_query(model, factory_id):
    if hasattr(model, "factory_id"):
        return select(model).where(model.factory_id == factory_id)
    return select(model).join(Product, Product.id == model.product_id).where(Product.factory_id == factory_id)


def delete_row(db, factory_id, entity, row_id) -> bool:
    _, model = ENTITIES[entity]
    obj = db.scalars(_scoped_query(model, factory_id).where(model.id == row_id)).first()
    if obj is None:
        return False
    db.delete(obj)
    db.commit()
    return True


def clear_rows(db, factory_id, entity) -> int:
    _, model = ENTITIES[entity]
    objs = db.scalars(_scoped_query(model, factory_id)).all()
    for o in objs:
        db.delete(o)
    db.commit()
    return len(objs)
