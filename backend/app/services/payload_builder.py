"""Glue between the backend's factory tables (P2) and the optimizer contract (P1).

Everything here is pure: it takes plain dict rows (as returned by data_service.list_rows) and returns the
`OptimizationInput` payload understood by `optcore`. No SQLAlchemy, so it is unit-tested without a database.

Mapping (backend entity / field  ->  optcore field)
    products.code, name                              -> products[].id, name
    machines.code, name, capacity_hours              -> machines[].id, name, capacity_hours
    materials.code, name, purchase_cost, limit       -> materials[].id, name, purchase_cost, purchase_limit
    inventory(item_type=material, item_id).quantity  -> materials[].stock            (default 0)
    regions.code, name, transport_capacity           -> regions[].id, name, transport_capacity
    routes.product_id, machine_id, time, cost        -> production[].product, machine, time_per_unit, cost_per_unit
    bom.product_id, material_id, qty_per_unit        -> bom[].product, material, qty_per_unit
    demand.product_id, region_id, quantity, price, ship_cost
                                                     -> demand[].product, region, quantity, price, ship_cost,
                                                        shortage_penalty (default: DEFAULT_SHORTAGE_PENALTY)
    budget.amount (first row)                        -> budget
Overrides (what-if / assistant confirmation) are applied last: budget, demand_policy, machines, demand, ...
"""
from __future__ import annotations

REQUIRED_ENTITIES = ["products", "machines", "materials", "regions", "routes", "bom", "demand", "budget"]
DEFAULT_SHORTAGE_PENALTY = 15.0       # team assumption (currency per unmet unit); shown as an assumption in Review, overridable
REQUIRED_FIELDS_FOR_AI = ["budget", "machine_capacity_hours", "material_stock", "demand", "prices", "bom"]


def completeness(rows_by_entity: dict[str, list[dict]]) -> dict:
    """Which required tables are empty, plus row counts — shown on the dashboard and in Guided Setup."""
    counts = {e: len(rows_by_entity.get(e, [])) for e in REQUIRED_ENTITIES + ["inventory", "resources", "resource_usage"]}
    missing = [e for e in REQUIRED_ENTITIES if counts[e] == 0]
    return {"entity_counts": counts, "missing_entities": missing, "complete": not missing}


def build_payload(rows_by_entity: dict[str, list[dict]], currency: str = "EGP", overrides: dict | None = None) -> dict:
    """rows_by_entity: {"products": [...], "machines": [...], ..., "inventory": [...]} as stored (ids, not codes)."""
    g = lambda e: rows_by_entity.get(e, [])
    pid = {str(r["id"]): r["code"] for r in g("products")}
    mid = {str(r["id"]): r["code"] for r in g("machines")}
    kid = {str(r["id"]): r["code"] for r in g("materials")}
    rid = {str(r["id"]): r["code"] for r in g("regions")}
    gid = {str(r["id"]): r["code"] for r in g("resources")}
    stock = {}
    for inv in g("inventory"):
        if inv.get("item_type") == "material" and str(inv.get("item_id")) in kid:
            stock[kid[str(inv["item_id"])]] = stock.get(kid[str(inv["item_id"])], 0.0) + float(inv["quantity"])
    budget_rows = g("budget")
    payload = {
        "template": "maximize_profit_v1",
        "currency": currency,
        "horizon_label": str(budget_rows[0].get("horizon", "week")) if budget_rows else "week",
        "demand_policy": "must_fulfil" if (overrides or {}).get("template") in ("minimize_cost_v1", "meet_demand_v1") else "shortage_allowed",
        "cost_convention": "conversion_only",
        "products": [{"id": r["code"], "name": r.get("name", ""), "unit": r.get("unit") or "unit"} for r in g("products")],
        "machines": [{"id": r["code"], "name": r.get("name", ""), "capacity_hours": float(r["capacity_hours"])} for r in g("machines")],
        "materials": [{"id": r["code"], "name": r.get("name", ""), "unit": r.get("unit") or "unit", "stock": float(stock.get(r["code"], 0.0)),
                       "purchase_cost": float(r["purchase_cost"]), "purchase_limit": float(r["purchase_limit"])} for r in g("materials")],
        "regions": [{"id": r["code"], "name": r.get("name", ""), "transport_capacity": float(r["transport_capacity"])} for r in g("regions")],
        "production": [{"product": pid[str(r["product_id"])], "machine": mid[str(r["machine_id"])],
                        "time_per_unit": float(r["time_per_unit"]), "cost_per_unit": float(r["cost_per_unit"])}
                       for r in g("routes") if str(r["product_id"]) in pid and str(r["machine_id"]) in mid],
        "bom": [{"product": pid[str(r["product_id"])], "material": kid[str(r["material_id"])], "qty_per_unit": float(r["qty_per_unit"])}
                for r in g("bom") if str(r["product_id"]) in pid and str(r["material_id"]) in kid],
        "demand": [{"product": pid[str(r["product_id"])], "region": rid[str(r["region_id"])], "quantity": float(r["quantity"]),
                    "price": float(r["price"]), "ship_cost": float(r.get("ship_cost") or 0.0),
                    "shortage_penalty": float(r.get("shortage_penalty") or DEFAULT_SHORTAGE_PENALTY)}
                   for r in g("demand") if str(r["product_id"]) in pid and str(r["region_id"]) in rid],
        "resources": [{"id": r["code"], "name": r.get("name") or r["code"], "unit": r.get("unit") or "h", "capacity": float(r["capacity"]),
                       "cost_per_unit": float(r.get("cost_per_unit") or 0.0)} for r in g("resources")],
        "resource_usage": [{"product": pid[str(r["product_id"])], "resource": gid[str(r["resource_id"])], "qty_per_unit": float(r["qty_per_unit"])}
                           for r in g("resource_usage") if str(r["product_id"]) in pid and str(r["resource_id"]) in gid],
        "budget": float(budget_rows[0]["amount"]) if budget_rows else 0.0,
        "time_limit_seconds": 30,
    }
    return apply_overrides(payload, overrides)


def apply_overrides(payload: dict, overrides: dict | None) -> dict:
    """What-if knobs. Simple keys replace; `machine_capacity: {"M2": 0}` patches one machine; `shortage_penalty` sets all."""
    if not overrides:
        return payload
    p = dict(payload)
    for k, v in overrides.items():
        if v is None:
            continue
        if k == "resource_capacity":
            p["resources"] = [{**r, "capacity": float(v.get(r["id"], r["capacity"]))} for r in p.get("resources", [])]
        elif k == "machine_capacity":
            p["machines"] = [{**m, "capacity_hours": float(v.get(m["id"], m["capacity_hours"]))} for m in p["machines"]]
        elif k == "shortage_penalty":
            p["demand"] = [{**d, "shortage_penalty": float(v)} for d in p["demand"]]
        elif k == "demand_scale":
            p["demand"] = [{**d, "quantity": float(d["quantity"]) * float(v)} for d in p["demand"]]
        else:
            p[k] = v
    return p


def model_preview(payload: dict) -> dict:
    """The model 'in words' for the Review screen (no maths symbols)."""
    P, M, K, R = len(payload["products"]), len(payload["machines"]), len(payload["materials"]), len(payload["regions"])
    G = payload.get("resources", [])
    short = payload.get("demand_policy") == "shortage_allowed"
    return {
        "template": payload["template"],
        "decide": [f"how many units of each product to make on each machine ({len(payload['production'])} routes)",
                   f"how much raw material to purchase ({K} materials)",
                   f"how many units to ship to each region ({len(payload['demand'])} product–region pairs)"],
        "objective": {"minimize_cost_v1": "minimize conversion cost + material purchases + transport" + (" + shortage penalty" if short else ""),
                      "meet_demand_v1": "meet ALL demand at minimum cost (answers: is it possible within the budget?)",
                      "maximize_output_v1": "maximize total units delivered (within capacity, materials, transport, budget)"}.get(
                      payload.get("template"), "maximize revenue − conversion cost − material purchases − transport" + (" − shortage penalty" if short else "")),
        "constraints": [f"machine hours ≤ capacity ({M})", f"material used ≤ stock + purchased ({K})", f"purchased ≤ supplier limit ({K})",
                        f"shipped ≤ produced ({P})", ("shipped + unmet = demand" if short else "shipped = demand (must fulfil)") + f" ({len(payload['demand'])})",
                        f"shipped ≤ transport capacity ({R})",
                        *[f"{g['name']} used ≤ {g['capacity']:g} {g['unit']}" for g in G],
                        f"total spend ≤ budget {payload['budget']:,.0f} {payload.get('currency', '')}"],
        "assumptions": [{"field": "planning_horizon", "value": payload.get("horizon_label", "week"), "note": "single period, no job sequencing"},
                        {"field": "cost_convention", "value": payload.get("cost_convention"), "note": "route cost_per_unit excludes materials"},
                        {"field": "demand_policy", "value": payload.get("demand_policy"), "note": "shortage penalty per unmet unit = " + str(payload["demand"][0]["shortage_penalty"] if payload["demand"] else 0)}],
    }


# ---------------------------------------------------------------- AI session helpers (pure)
AVAILABLE_BY_FIELD = {"budget": "budget", "machine_capacity_hours": "machines", "machine_count": "machines",
                      "material_stock": "materials", "demand": "demand", "prices": "demand", "bom": "bom"}


def factory_context(rows_by_entity: dict[str, list[dict]], currency: str) -> dict:
    """What the AI module receives as FACTORY_CONTEXT (data facts only, never 'confirmed')."""
    c = completeness(rows_by_entity)
    return {"factory_context": {"currency": currency, "available_tables": [e for e in REQUIRED_ENTITIES if e not in c["missing_entities"]],
                                "machines": [{"code": m["code"], "capacity_hours": float(m["capacity_hours"])} for m in rows_by_entity.get("machines", [])][:10]}}


def fill_from_factory_data(extraction: dict, rows_by_entity: dict[str, list[dict]]) -> dict:
    """Post-process the AI result: required fields that exist in stored tables become source='uploaded_file'
    instead of 'missing'. The AI never sees or invents these numbers; the backend attaches the facts."""
    ex = dict(extraction); fields = dict(ex.get("fields", {})); missing = list(ex.get("missing_fields", []))
    c = completeness(rows_by_entity); available = set(REQUIRED_ENTITIES) - set(c["missing_entities"])
    for f, entity in AVAILABLE_BY_FIELD.items():
        fv = fields.get(f)
        has_value = fv is not None and fv.get("value") not in (None, "")
        if not has_value and entity in available:
            fields[f] = {"value": "from factory data", "unit": None, "source": "uploaded_file", "confirmed": False}
            if f in missing: missing.remove(f)
    if "horizon" in missing:                                       # MVP scope is one week
        fields["horizon"] = {"value": "week", "unit": None, "source": "assumption", "confirmed": False}; missing.remove("horizon")
    if "objective" in missing and ex.get("template") == "maximize_profit_v1":
        fields["objective"] = {"value": "maximize_profit", "unit": None, "source": "assumption", "confirmed": False}; missing.remove("objective")
    ex["fields"] = fields; ex["missing_fields"] = missing
    ex["clarification_questions"] = [q for q in ex.get("clarification_questions", []) if q.get("field") in missing]
    ex["requires_user_confirmation"] = True
    ex["can_confirm"] = (not missing) and ex.get("template") == "maximize_profit_v1" and c["complete"]
    ex["missing_entities"] = c["missing_entities"]
    return ex


def apply_answers(extraction: dict, answers: dict) -> dict:
    """Manager answered clarification questions / edited values -> confirmed user values."""
    ex = dict(extraction); fields = dict(ex.get("fields", {})); missing = list(ex.get("missing_fields", []))
    for f, v in (answers or {}).items():
        if isinstance(v, dict):
            fields[f] = {"value": v.get("value"), "unit": v.get("unit"), "source": "user", "confirmed": True}
        else:
            fields[f] = {"value": v, "unit": None, "source": "user", "confirmed": True}
        if f in missing: missing.remove(f)
    ex["fields"] = fields; ex["missing_fields"] = missing
    ex["clarification_questions"] = [q for q in ex.get("clarification_questions", []) if q.get("field") in missing]
    ex["can_confirm"] = (not missing) and ex.get("template") == "maximize_profit_v1" and not ex.get("missing_entities")
    return ex


def overrides_from_extraction(extraction: dict) -> dict:
    """Turn confirmed AI fields into payload overrides (only numeric/user-provided values)."""
    out = {}
    f = extraction.get("fields", {})
    b = f.get("budget", {})
    if isinstance(b.get("value"), (int, float)) and b.get("source") == "user":
        out["budget"] = float(b["value"])
    dp = f.get("demand_policy", {}).get("value")
    if dp in ("must_fulfil", "shortage_allowed"):
        out["demand_policy"] = dp
    return out
