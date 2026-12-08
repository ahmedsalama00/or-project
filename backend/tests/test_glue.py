"""Pure tests for the integration layer — no database, no network, no Gemini key.

Run:  cd backend && python -m pytest tests/test_glue.py -q        (or:  python tests/test_glue.py)
Covers: payload_builder (DB rows -> optimizer payload), offline extractor (P3 schema), run_tools (P1 solve/compare/export),
assistant_service end-to-end in offline mode.
"""
import os, sys, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("AI_MODE", "offline")

from app.services import payload_builder as pb, run_tools, assistant_service  # noqa: E402
from app.ai.offline_extractor import extract_offline  # noqa: E402
from app.ai.schemas import ExtractionResult  # noqa: E402


def _ids(n):
    return [str(uuid.uuid4()) for _ in range(n)]


def demo_rows():
    """Mimics data_service.list_rows output (ids + FK ids, not codes) for the teammate's seed factory."""
    fid = str(uuid.uuid4())
    p1, p2, p3 = _ids(3); m1, m2, m3 = _ids(3); w1, s1, f1 = _ids(3); r1, r2 = _ids(2)
    return fid, {
        "products": [{"id": p1, "factory_id": fid, "code": "P1", "name": "Chair"}, {"id": p2, "factory_id": fid, "code": "P2", "name": "Table"}, {"id": p3, "factory_id": fid, "code": "P3", "name": "Shelf"}],
        "machines": [{"id": m1, "code": "M1", "name": "Cutter", "capacity_hours": 40.0}, {"id": m2, "code": "M2", "name": "Assembler", "capacity_hours": 35.0}, {"id": m3, "code": "M3", "name": "Painter", "capacity_hours": 30.0}],
        "materials": [{"id": w1, "code": "W1", "name": "Wood", "purchase_cost": 10.0, "purchase_limit": 1000.0}, {"id": s1, "code": "S1", "name": "Steel", "purchase_cost": 15.0, "purchase_limit": 500.0}, {"id": f1, "code": "F1", "name": "Fabric", "purchase_cost": 5.0, "purchase_limit": 800.0}],
        "regions": [{"id": r1, "code": "R1", "name": "Cairo", "transport_capacity": 500.0}, {"id": r2, "code": "R2", "name": "Alexandria", "transport_capacity": 400.0}],
        "routes": [{"id": _ids(1)[0], "product_id": p1, "machine_id": m1, "time_per_unit": 0.5, "cost_per_unit": 2.0}, {"id": _ids(1)[0], "product_id": p1, "machine_id": m2, "time_per_unit": 0.4, "cost_per_unit": 3.0},
                   {"id": _ids(1)[0], "product_id": p2, "machine_id": m1, "time_per_unit": 0.8, "cost_per_unit": 4.0}, {"id": _ids(1)[0], "product_id": p2, "machine_id": m3, "time_per_unit": 0.6, "cost_per_unit": 3.0},
                   {"id": _ids(1)[0], "product_id": p3, "machine_id": m2, "time_per_unit": 0.5, "cost_per_unit": 2.0}, {"id": _ids(1)[0], "product_id": p3, "machine_id": m3, "time_per_unit": 0.3, "cost_per_unit": 2.0}],
        "bom": [{"id": _ids(1)[0], "product_id": p1, "material_id": w1, "qty_per_unit": 2.0}, {"id": _ids(1)[0], "product_id": p1, "material_id": f1, "qty_per_unit": 1.0},
                {"id": _ids(1)[0], "product_id": p2, "material_id": w1, "qty_per_unit": 4.0}, {"id": _ids(1)[0], "product_id": p2, "material_id": s1, "qty_per_unit": 1.0},
                {"id": _ids(1)[0], "product_id": p3, "material_id": w1, "qty_per_unit": 3.0}, {"id": _ids(1)[0], "product_id": p3, "material_id": s1, "qty_per_unit": 1.0}],
        "inventory": [{"id": _ids(1)[0], "item_type": "product", "item_id": p1, "quantity": 10.0}, {"id": _ids(1)[0], "item_type": "material", "item_id": w1, "quantity": 100.0}],
        "demand": [{"id": _ids(1)[0], "product_id": p1, "region_id": r1, "quantity": 50.0, "price": 120.0, "ship_cost": 5.0},
                   {"id": _ids(1)[0], "product_id": p2, "region_id": r1, "quantity": 30.0, "price": 300.0, "ship_cost": 8.0},
                   {"id": _ids(1)[0], "product_id": p3, "region_id": r2, "quantity": 40.0, "price": 150.0, "ship_cost": 6.0}],
        "budget": [{"id": _ids(1)[0], "horizon": "week", "amount": 500000.0}],
    }


def test_completeness_detects_missing_tables():
    _, rows = demo_rows()
    assert pb.completeness(rows)["complete"] is True
    rows2 = dict(rows); rows2["bom"] = []
    c = pb.completeness(rows2)
    assert c["complete"] is False and "bom" in c["missing_entities"]


def test_build_payload_matches_optimizer_schema_and_solves():
    _, rows = demo_rows()
    payload = pb.build_payload(rows, "EGP")
    inp = run_tools.validate_payload(payload)              # raises if the contract is broken
    assert inp.budget == 500000 and len(inp.products) == 3
    wood = next(m for m in inp.materials if m.id == "W1")
    assert wood.stock == 100                              # stock comes from the inventory table
    res = run_tools.solve(payload)
    assert res["status"] in ("OPTIMAL", "FEASIBLE") and res["is_mock"] is False
    assert all(c["ok"] for c in res["constraint_checks"])
    assert res["financials"]["cash_spent"] <= 500000 + 1e-6


def test_overrides_budget_and_capacity():
    _, rows = demo_rows()
    p = pb.build_payload(rows, "EGP", {"budget": 1500, "machine_capacity": {"M1": 10}, "demand_policy": "shortage_allowed"})
    assert p["budget"] == 1500 and p["demand_policy"] == "shortage_allowed"
    assert next(m for m in p["machines"] if m["id"] == "M1")["capacity_hours"] == 10
    res = run_tools.solve(p)
    assert res["status"] in ("OPTIMAL", "FEASIBLE")
    assert res["financials"]["cash_spent"] <= 1500 + 1e-6


def test_infeasible_is_reported_not_crashed():
    _, rows = demo_rows()
    p = pb.build_payload(rows, "EGP", {"machine_capacity": {"M1": 0.1, "M2": 0.1, "M3": 0.1}, "demand_policy": "must_fulfil"})
    res = run_tools.solve(p)
    assert res["status"] == "INFEASIBLE" and res["diagnostics"]["summary"]


def test_compare_and_export():
    _, rows = demo_rows()
    a = pb.build_payload(rows, "EGP"); b = pb.build_payload(rows, "EGP", {"budget": 2000})
    runs = [{"run_id": "A", "scenario_name": "base", "status": "DONE", "input": a, "result": run_tools.solve(a)},
            {"run_id": "B", "scenario_name": "tight", "status": "DONE", "input": b, "result": run_tools.solve(b)}]
    cmp_ = run_tools.compare(runs)
    assert len(cmp_["metrics"]) == 2 and cmp_["deltas_vs_first"][0]["vs"] == "A"
    assert any("budget" in w for w in cmp_["warnings"])
    csv_text = run_tools.export_csv(runs[0])
    assert "PRODUCTION_PLAN" in csv_text and "FINANCIALS" in csv_text


def test_offline_extractor_returns_teammate_schema():
    r = extract_offline("عايز أعظم الربح الأسبوع ده، الميزانية 300 ألف جنيه وعندي 3 ماكينات", {})
    assert isinstance(r, ExtractionResult)
    assert r.template == "maximize_profit_v1" and r.language == "ar"
    assert r.fields["budget"].value == 300000 and r.fields["machine_count"].value == 3
    assert r.requires_user_confirmation is True
    r2 = extract_offline("I want to produce 2,000 units this week, but I have a limited budget and only two machines available.", {})
    assert r2.fields["target_output"].value == 2000 and "budget" in r2.missing_fields
    assert any(q.field == "budget" for q in r2.clarification_questions)


def test_assistant_flow_offline_until_confirm():
    _, rows = demo_rows()
    ex = assistant_service.run_extraction("Maximize profit this week with a budget of 250000 EGP", rows, "EGP")
    assert ex["engine"] == "offline" and ex["template"] == "maximize_profit_v1"
    # factory tables already contain capacity / stock / demand / prices / bom → marked as uploaded_file
    assert ex["fields"]["machine_capacity_hours"]["source"] == "uploaded_file"
    assert ex["can_confirm"] is True and ex["missing_fields"] == []
    ov = pb.overrides_from_extraction(ex)
    assert ov["budget"] == 250000
    payload = pb.build_payload(rows, "EGP", ov)
    assert payload["budget"] == 250000
    assert run_tools.solve(payload)["status"] in ("OPTIMAL", "FEASIBLE")


def test_assistant_asks_when_budget_missing_then_answer_closes_it():
    _, rows = demo_rows()
    rows["budget"] = []                                    # no budget stored and none in the message -> must ask
    ex = assistant_service.run_extraction("I want to maximize profit", rows, "EGP")
    assert "budget" in ex["missing_fields"] and ex["can_confirm"] is False
    assert any(q["field"] == "budget" for q in ex["clarification_questions"])
    ex2 = pb.apply_answers(ex, {"budget": {"value": 120000, "unit": "EGP"}})
    assert ex2["fields"]["budget"]["value"] == 120000 and "budget" not in ex2["missing_fields"]
    # the budget table is still empty, but the confirmed answer becomes an override on the payload:
    payload = pb.build_payload(rows, "EGP", pb.overrides_from_extraction(ex2))
    assert payload["budget"] == 120000 and run_tools.solve(payload)["status"] in ("OPTIMAL", "FEASIBLE")


if __name__ == "__main__":
    import inspect
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn(); print("PASS", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, "->", repr(e))
    sys.exit(1 if fails else 0)
