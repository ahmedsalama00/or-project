"""Infeasibility diagnosis.

When the MILP is INFEASIBLE (typically `demand_policy = must_fulfil` with demand beyond what
capacity / materials / transport / budget allow), the manager needs to know *which* limits
are responsible and *by how much* they would have to move.

Two techniques, cheapest first:

1. Aggregate bound checks (no solver)  — necessary conditions that are quick to explain:
     total transport into r  ≥ demand into r
     Σ_p d_p · min_m t_pm    ≤ Σ_m cap_m            (lower bound on hours needed)
     Σ_p b_pk d_p            ≤ S_k + L_k            (lower bound on material needed)
     cheapest conceivable cash ≤ B
2. Elastic (phase-1) model — the standard LP/MIP technique: add a non-negative slack e_i to every
   "≤" constraint and the budget, keep demand hard, and minimise Σ e_i (weighted).  The optimal
   slacks say exactly how much each limit must be relaxed to make the instance feasible — e.g.
   "capacity[M2] needs +37.5 h, budget needs +120,000". Requires OR-Tools.

diagnose(pd) -> dict  {"aggregate": [...], "elastic": {constraint: extra_needed}, "summary": [...]}
"""
from __future__ import annotations
from .data import ProblemData

try:
    from ortools.linear_solver import pywraplp
    _ORT = True
except ImportError:
    _ORT = False


def aggregate_checks(pd: ProblemData) -> list[str]:
    out = []
    dem_p = {p: sum(v for (pp, _), v in pd.d.items() if pp == p) for p in pd.P}
    if not pd.shortage_allowed:
        for r in pd.R:
            need = sum(v for (_, rr), v in pd.d.items() if rr == r)
            if need > pd.T[r] + 1e-9:
                out.append(f"transport[{r}]: demand {need:g} units > transport capacity {pd.T[r]:g}")
        hours_lb = 0.0
        for p, dp in dem_p.items():
            routes = pd.routes_of.get(p, [])
            if not routes and dp > 0:
                out.append(f"product {p}: demand {dp:g} but no production route")
            elif routes:
                hours_lb += dp * min(pd.t[(p, m)] for m in routes)
        if hours_lb > sum(pd.cap.values()) + 1e-9:
            out.append(f"machine hours: at least {hours_lb:.1f} h needed > {sum(pd.cap.values()):.1f} h available")
        for k in pd.K:
            need = sum(pd.b.get((p, k), 0) * dem_p[p] for p in pd.P)
            if need > pd.S[k] + pd.L[k] + 1e-9:
                out.append(f"material[{k}]: {need:.1f} needed > stock {pd.S[k]:g} + purchase limit {pd.L[k]:g}")
        for g in pd.Q:
            need = sum(pd.g.get((p, g), 0) * dem_p[p] for p in pd.P)
            if need > pd.G[g] + 1e-9:
                out.append(f"resource[{g}]: {need:.1f} {pd.gu[g]} needed > {pd.G[g]:g} available")
        cash_lb = sum(dp * (min(pd.c[(p, m)] for m in pd.routes_of[p]) + pd.material_cost_per_unit(p) + pd.resource_cost_per_unit(p)) for p, dp in dem_p.items() if pd.routes_of.get(p))
        if cash_lb > pd.B + 1e-9:
            out.append(f"budget: fulfilling demand costs at least {cash_lb:,.0f} > budget {pd.B:,.0f}")
    if pd.B <= 0:
        out.append("budget is zero")
    return out


def elastic_relaxation(pd: ProblemData) -> dict[str, float]:
    """Minimise total weighted violation. Returns {constraint_name: amount_to_relax} for the non-zero slacks."""
    if not _ORT:
        return {}
    from .mip import Model
    model = Model(pd, relax_integrality=True)      # LP is enough to measure violation; GLOP is fast
    sv = model.solver; inf = sv.infinity()
    slack = {}
    for name, con in model.cons.items():
        if name.startswith("demand"):
            continue                                # demand stays hard: that is what we want to satisfy
        e = sv.NumVar(0, inf, f"e[{name}]")
        con.SetCoefficient(e, -1.0)                 # lhs − e ≤ rhs   ⇔   lhs ≤ rhs + e
        slack[name] = e
    # weights: express every slack in "money-like" units so hours and kg are comparable
    weight = {}
    for name in slack:
        if name.startswith("capacity"):   weight[name] = 1000.0   # 1 machine-hour ≈ 1000 (tunable)
        elif name.startswith("material"): weight[name] = 100.0
        elif name.startswith("transport"):weight[name] = 100.0
        elif name.startswith("resource"): weight[name] = 500.0
        else:                             weight[name] = 1.0      # budget: 1 EGP = 1
    sv.Minimize(sum(weight[n] * e for n, e in slack.items()))
    sv.Solve()
    return {n: round(e.solution_value(), 3) for n, e in slack.items() if e.solution_value() > 1e-6}


def diagnose(pd: ProblemData) -> dict:
    agg = aggregate_checks(pd)
    el = elastic_relaxation(pd)
    summary = list(agg)
    for name, amt in sorted(el.items(), key=lambda kv: -kv[1]):
        unit = "h" if name.startswith("capacity") else ("EGP" if name == "budget" else (pd.gu.get(name[9:-1], "units") if name.startswith("resource") else "units"))
        summary.append(f"{name}: relax by +{amt:,.1f} {unit}")
    if not summary:
        summary.append("No single aggregate limit explains infeasibility; the conflict is a combination of constraints "
                       "(install ortools for the elastic analysis).")
    hint = ("Options: switch demand_policy to shortage_allowed, raise the limits listed above, or reduce demand."
            if not pd.shortage_allowed else "Check for zero budget / zero capacities / broken routes.")
    return {"aggregate": agg, "elastic": el, "summary": summary, "hint": hint}
