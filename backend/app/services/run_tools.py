"""Pure helpers around optimizer results: solver invocation, scenario comparison, CSV export. No database code."""
from __future__ import annotations
import csv, io, sys
from pathlib import Path

# make the optimization-core package importable when the repo folders sit side by side (no pip install needed)
_CORE = Path(__file__).resolve().parents[3] / "optimization-core" / "src"
if _CORE.exists() and str(_CORE) not in sys.path:
    sys.path.insert(0, str(_CORE))
from optcore import solve_optimization, OptimizationInput, ORTOOLS_AVAILABLE, MODEL_VERSION, TEMPLATES  # noqa: E402

METRICS = ["profit", "revenue", "production_cost", "material_purchase_cost", "transport_cost", "shortage_penalty", "cash_spent", "budget_used_pct"]


def validate_payload(payload: dict) -> OptimizationInput:
    """Raises pydantic.ValidationError with a precise message (e.g. 'bom: unknown product X')."""
    return OptimizationInput.model_validate(payload)


def solve(payload: dict, method: str = "auto") -> dict:
    """Run the optimizer and return the result as a dict that also carries the backend's legacy key `solver_status`."""
    res = solve_optimization(payload, method=method).model_dump()
    res["solver_status"] = res["status"]
    res["is_mock"] = False
    return res


def summarize(run: dict) -> dict:
    """One row for lists / comparison tables. `run` = {"run_id", "scenario_name", "method", "status", "solver_status", "result"}."""
    res = run.get("result") or {}; fin = res.get("financials") or {}
    util = res.get("utilization") or []; ship = res.get("shipments") or []
    dem = sum(s.get("demand", 0) for s in ship)
    cost = sum(fin.get(k) or 0 for k in ("production_cost", "material_purchase_cost", "transport_cost", "shortage_penalty")) if fin else None
    return {"run_id": run["run_id"], "scenario_name": run.get("scenario_name"),
            "label": run.get("scenario_name") or (run.get("method") or res.get("method") or run["run_id"][:8]),
            "method": run.get("method") or res.get("method"), "total_cost": cost, "input_source": run.get("input_source"),
            "template": run.get("template") or res.get("template"), "objective_label": res.get("objective_label"), "objective_sense": res.get("objective_sense"),
            "status": run.get("status"), "solver_status": run.get("solver_status") or res.get("status"),
            "objective_value": res.get("objective_value"), "solve_time_ms": res.get("solve_time_ms"), "created_at": run.get("created_at"),
            **{m: fin.get(m) for m in METRICS},
            "avg_utilization_pct": round(sum(u["pct"] for u in util) / len(util), 2) if util else None,
            "demand_fulfilled_pct": round(100 * sum(s["quantity"] for s in ship) / dem, 2) if dem else None}


def compare(runs: list[dict]) -> dict:
    rows = [summarize(r) for r in runs]
    base = runs[0]; warnings = []
    for r in runs[1:]:
        bi, ri = base.get("input") or {}, r.get("input") or {}
        if ri.get("template") != bi.get("template"): warnings.append(f"{r['run_id']}: different template")
        if ri.get("demand_policy") != bi.get("demand_policy"): warnings.append(f"{r['run_id']}: different demand_policy ({ri.get('demand_policy')})")
        if ri.get("budget") != bi.get("budget"): warnings.append(f"{r['run_id']}: different budget ({ri.get('budget')})")
        if (r.get("result") or {}).get("is_mock"): warnings.append(f"{r['run_id']}: MOCK result")
    for r in runs:
        if (r.get("result") or {}).get("method") == "heuristic_fallback": warnings.append(f"{r['run_id'][:8]}: heuristic fallback (OR-Tools not installed) - not proven optimal")
    deltas = []
    for row in rows[1:]:
        d = {"run_id": row["run_id"], "vs": rows[0]["run_id"]}
        for m in METRICS + ["total_cost", "avg_utilization_pct", "demand_fulfilled_pct", "objective_value"]:
            a, b = rows[0].get(m), row.get(m)
            d[m] = round(b - a, 2) if (a is not None and b is not None) else None
        deltas.append(d)
    return {"metrics": rows, "deltas_vs_first": deltas, "deltas": deltas,
            "compatibility_warnings": warnings, "warnings": warnings}


def export_csv(run: dict) -> str:
    res = run.get("result") or {}
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["run_id", run["run_id"], "scenario", run.get("scenario_name", ""), "status", run.get("status"), "solver_status", res.get("status"), "method", res.get("method"), "model_version", res.get("model_version")])
    def block(title, header, rows):
        w.writerow([]); w.writerow([title] + header)
        for r in rows: w.writerow([""] + r)
    block("FINANCIALS", ["metric", "value"], [[k, v] for k, v in (res.get("financials") or {}).items()])
    block("PRODUCTION_PLAN", ["product", "machine", "quantity"], [[p["product"], p["machine"], p["quantity"]] for p in res.get("production_plan", [])])
    block("MATERIALS", ["material", "consumed", "from_stock", "purchased", "purchase_limit"], [[m["material"], m["consumed"], m["from_stock"], m["purchased"], m["purchase_limit"]] for m in res.get("material_usage", [])])
    block("SHIPMENTS", ["product", "region", "quantity", "demand", "unmet"], [[s["product"], s["region"], s["quantity"], s["demand"], s["unmet"]] for s in res.get("shipments", [])])
    block("UTILIZATION", ["machine", "used_hours", "capacity_hours", "pct"], [[u["machine"], u["used_hours"], u["capacity_hours"], u["pct"]] for u in res.get("utilization", [])])
    block("CONSTRAINT_CHECKS", ["name", "lhs", "op", "rhs", "ok", "slack"], [[c["name"], c["lhs"], c["op"], c["rhs"], c["ok"], c["slack"]] for c in res.get("constraint_checks", [])])
    block("BINDING_CONSTRAINTS", ["name"], [[b] for b in res.get("binding_constraints", [])])
    block("WARNINGS", ["text"], [[x] for x in res.get("warnings", [])])
    return buf.getvalue()
