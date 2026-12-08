"""Test suite for optcore.   Run:  pytest optimization-core/tests -q     or   python optimization-core/tests/test_core.py

Covers: schema validation · hand-solved instance (known optimum) · pilot dataset · validator catches a tampered plan ·
baseline never beats the exact solver · INFEASIBLE + diagnostics · zero budget · monotonicity under budget increase ·
determinism · sensitivity output shape.
"""
import copy, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from optcore import solve_optimization, solve_baseline, validate, diagnose, sensitivity, OptimizationInput, ORTOOLS_AVAILABLE

PAYLOAD = json.load(open(os.path.join(HERE, "..", "..", "sample-data", "v1", "payload.json")))


def tiny():
    """2 products, 2 machines, 1 material, 1 region. Hand solution:
       A: margin 50−10−2 = 38/unit, 1 h/unit on M1 (100 h), demand 80  → 80 units
       B: margin 40−10−2 = 28/unit, 1 h/unit on M2 (50 h),  demand 80  → 50 units
       material: 130 kg needed, 100 in stock (free) → buy 30 → profit = 80·40 + 50·30 − 30·2 = 3200+1500−60 = 4640
    """
    return {"products": [{"id": "A"}, {"id": "B"}],
            "machines": [{"id": "M1", "capacity_hours": 100}, {"id": "M2", "capacity_hours": 50}],
            "materials": [{"id": "K1", "stock": 100, "purchase_cost": 2, "purchase_limit": 1000}],
            "regions": [{"id": "R1", "transport_capacity": 1000}],
            "production": [{"product": "A", "machine": "M1", "time_per_unit": 1, "cost_per_unit": 10},
                           {"product": "B", "machine": "M2", "time_per_unit": 1, "cost_per_unit": 10}],
            "bom": [{"product": "A", "material": "K1", "qty_per_unit": 1}, {"product": "B", "material": "K1", "qty_per_unit": 1}],
            "demand": [{"product": "A", "region": "R1", "quantity": 80, "price": 50}, {"product": "B", "region": "R1", "quantity": 80, "price": 40}],
            "budget": 100000, "demand_policy": "shortage_allowed"}


def all_ok(res): return all(c.ok for c in res.constraint_checks)


def test_schema_rejects_unknown_references():
    bad = tiny(); bad["bom"][0]["product"] = "ZZZ"
    try: OptimizationInput.model_validate(bad); assert False
    except Exception as e: assert "unknown product" in str(e)


def test_hand_solved_instance():
    res = solve_optimization(tiny())
    assert res.status in ("OPTIMAL", "FEASIBLE") and all_ok(res)
    assert abs(res.financials.profit - 4640) < 1e-6, res.financials
    if ORTOOLS_AVAILABLE: assert res.status == "OPTIMAL" and res.method == "ortools_mip"


def test_pilot_dataset_feasible_and_validated():
    res = solve_optimization(PAYLOAD)
    assert res.status in ("OPTIMAL", "FEASIBLE") and all_ok(res)
    assert res.financials.cash_spent <= PAYLOAD["budget"] + 1e-6
    assert res.binding_constraints, "pilot instance should have at least one binding constraint"


def test_validator_catches_tampered_plan():
    res = solve_optimization(tiny()); bad = res.model_copy(deep=True)
    bad.production_plan[0].quantity += 1000                      # breaks capacity[M1] and balance
    assert any(not c.ok for c in validate(tiny(), bad))
    assert all(c.ok for c in validate(tiny(), res))              # and the genuine plan still passes


def test_baseline_is_feasible_and_not_better_than_exact():
    base = solve_baseline(PAYLOAD); opt = solve_optimization(PAYLOAD)
    assert base.method == "baseline_greedy" and all_ok(base)
    if ORTOOLS_AVAILABLE: assert opt.financials.profit >= base.financials.profit - 1e-6


def test_infeasible_must_fulfil_with_diagnostics():
    p = copy.deepcopy(tiny()); p["demand_policy"] = "must_fulfil"; p["demand"][0]["quantity"] = 5000
    res = solve_optimization(p)
    assert res.status == "INFEASIBLE"
    assert any("machine hours" in s or "capacity" in s for s in res.diagnostics["summary"]), res.diagnostics
    if ORTOOLS_AVAILABLE: assert "capacity[M1]" in res.diagnostics["elastic"]


def test_zero_budget_with_shortage_allowed():
    p = copy.deepcopy(tiny()); p["budget"] = 0
    res = solve_optimization(p)
    assert res.status in ("OPTIMAL", "FEASIBLE") and res.financials.cash_spent == 0 and all_ok(res)


def test_more_budget_never_hurts():
    p = copy.deepcopy(PAYLOAD); p["budget"] = PAYLOAD["budget"] * 1.2
    if ORTOOLS_AVAILABLE:
        assert solve_optimization(p).financials.profit >= solve_optimization(PAYLOAD).financials.profit - 1e-6


def test_deterministic():
    a, b = solve_optimization(PAYLOAD), solve_optimization(PAYLOAD)
    assert a.model_dump(exclude={"solve_time_ms"}) == b.model_dump(exclude={"solve_time_ms"})


def test_sensitivity_shape():
    out = sensitivity(PAYLOAD)
    assert set(out) == {"lp_objective", "shadow_prices", "note"}
    if ORTOOLS_AVAILABLE:
        assert out["lp_objective"] is not None and out["shadow_prices"], out


def test_resources_constraint_and_cost():
    """A shared resource (labour, 60 h, 0.5 h/unit of A, 10/h) caps A at 120 h-equivalents and its cost is counted once."""
    base = solve_optimization(tiny())
    inp2 = tiny()
    inp2["resources"] = [{"id": "LAB", "name": "Labour", "unit": "h", "capacity": 30.0, "cost_per_unit": 10}]
    inp2["resource_usage"] = [{"product": "A", "resource": "LAB", "qty_per_unit": 0.5}]       # A limited to 60 units
    res = solve_optimization(inp2)
    assert res.status in ("OPTIMAL", "FEASIBLE") and all_ok(res)
    lab = next(r for r in res.resource_use if r.resource == "LAB")
    assert lab.used <= 30.0 + 1e-6 and abs(lab.pct - 100.0) < 1e-6                             # binding: A is the best product
    assert sum(l.quantity for l in res.production_plan if l.product == "A") == 60
    assert abs(lab.cost - 10 * lab.used) < 1e-6 and abs(res.financials.resource_cost - lab.cost) < 1e-6
    assert any(c.name == "resource[LAB]" and c.ok for c in res.constraint_checks)
    assert res.financials.profit < base.financials.profit                                        # an extra limit + cost can only hurt
    inp3 = tiny(); inp3["resources"] = inp2["resources"]; inp3["resource_usage"] = inp2["resource_usage"]; inp3["demand_policy"] = "must_fulfil"
    bad = solve_optimization(inp3)
    assert bad.status == "INFEASIBLE" and any("resource[LAB]" in x for x in bad.diagnostics["summary"])


if __name__ == "__main__":
    import traceback
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try: fn(); print("PASS", name)
            except Exception: fails += 1; print("FAIL", name); traceback.print_exc()
    print("ortools available:", ORTOOLS_AVAILABLE, "| failures:", fails); sys.exit(1 if fails else 0)
