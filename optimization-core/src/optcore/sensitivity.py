"""Sensitivity analysis — "what is one more unit of each resource worth?"

Shadow prices (dual values) are only defined for linear programs, so we solve the **LP relaxation**
(integrality dropped, GLOP backend) and read the duals of every ≤ constraint:

    shadow_price[capacity[M1]] = 85.0   →  one extra machine-hour on M1 raises (LP) profit by ≈ 85 EGP
    shadow_price[budget]       = 0.42   →  one extra EGP of budget returns ≈ 0.42 EGP of profit
    shadow_price[...]          = 0      →  the constraint is not binding; more of it is worthless

For the MILP the numbers are an approximation (valid in a neighbourhood), which is exactly how they are
used in practice: to rank which bottleneck to relax first. We report them next to the binding list.

Also provided: `scenario_sweep` — re-solve for a list of budgets (or any override) and tabulate
status / profit, which is the "what-if" curve shown in the UI and the report.

sensitivity(pd) -> {"lp_objective": float, "shadow_prices": {name: value}, "note": str}
"""
from __future__ import annotations
from .data import ProblemData

try:
    from ortools.linear_solver import pywraplp
    _ORT = True
except ImportError:
    _ORT = False


def sensitivity(pd: ProblemData) -> dict:
    if not _ORT:
        return {"lp_objective": None, "shadow_prices": {}, "note": "ortools not installed"}
    from .mip import Model
    model = Model(pd, relax_integrality=True)
    status = model.solver.Solve()
    if status != pywraplp.Solver.OPTIMAL:
        return {"lp_objective": None, "shadow_prices": {}, "note": "LP relaxation not optimal (status %s)" % status}
    prices = {}
    for name, con in model.cons.items():
        if name.startswith("demand"):
            continue
        dv = con.dual_value()
        if abs(dv) > 1e-6:
            prices[name] = round(dv, 4)
    # purchase limits are variable bounds: their value is the reduced cost of q_k when at the bound
    for k, var in model.q.items():
        if abs(var.solution_value() - pd.L[k]) < 1e-6 and abs(var.reduced_cost()) > 1e-6:
            prices[f"purchase[{k}]"] = round(-var.reduced_cost(), 4)
    return {"lp_objective": round(model.solver.Objective().Value(), 2),
            "shadow_prices": dict(sorted(prices.items(), key=lambda kv: -abs(kv[1]))),
            "note": "Dual values of the LP relaxation (GLOP). Approximate for the integer model; use to rank bottlenecks."}


def scenario_sweep(payload: dict, field: str, values: list, method: str = "auto") -> list[dict]:
    """Re-solve `payload` with payload[field] = v for each v. Returns one summary row per value."""
    from . import solve_optimization
    rows = []
    for v in values:
        p = dict(payload); p[field] = v
        r = solve_optimization(p, method=method)
        rows.append({field: v, "status": r.status, "method": r.method, "profit": r.financials.profit,
                     "cash_spent": r.financials.cash_spent, "binding": r.binding_constraints[:4]})
    return rows
