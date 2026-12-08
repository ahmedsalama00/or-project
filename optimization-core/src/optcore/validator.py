"""Independent solution validator.

Deliberately does NOT use any solver object: it takes the plan as plain numbers (Solution) and
re-evaluates every constraint of docs/formulation.md with ordinary arithmetic. This protects
against modelling bugs (a swapped index, a missing term) that the solver cannot notice because
it faithfully solves whatever model it was given.

check(pd, sol) -> list[ConstraintCheck]      one row per constraint, with lhs/op/rhs/slack/ok
attach(pd, sol, res) -> res                  adds checks, binding constraints and warnings to a result
"""
from __future__ import annotations
from .data import ProblemData
from .solution import Solution
from .schemas import ConstraintCheck, OptimizationResult

TOL = 1e-6


def _row(name, lhs, op, rhs) -> ConstraintCheck:
    ok = lhs <= rhs + TOL if op == "<=" else abs(lhs - rhs) <= 1e-4
    return ConstraintCheck(name=name, lhs=round(lhs, 6), op=op, rhs=round(rhs, 6), ok=ok, slack=round(rhs - lhs, 6))


def check(pd: ProblemData, sol: Solution) -> list[ConstraintCheck]:
    rows = []
    for m in pd.M:
        rows.append(_row(f"capacity[{m}]", sol.hours_used(pd, m), "<=", pd.cap[m]))
    for k in pd.K:
        rows.append(_row(f"material[{k}]", sol.material_consumed(pd, k), "<=", pd.S[k] + sol.q.get(k, 0.0)))
        rows.append(_row(f"purchase[{k}]", sol.q.get(k, 0.0), "<=", pd.L[k]))
    for p in pd.P:
        rows.append(_row(f"balance[{p}]", sum(v for (pp, _), v in sol.s.items() if pp == p), "<=", sol.produced(pd, p)))
    for (p, r), dem in pd.d.items():
        shipped = sol.s.get((p, r), 0.0)
        rows.append(_row(f"demand[{p},{r}]", shipped + (sol.u.get((p, r), 0.0) if pd.shortage_allowed else 0.0), "==", dem))
    for r in pd.R:
        rows.append(_row(f"transport[{r}]", sol.shipped_to(pd, r), "<=", pd.T[r]))
    for g in pd.Q:
        rows.append(_row(f"resource[{g}]", sol.resource_used(pd, g), "<=", pd.G[g]))
    rows.append(_row("budget", sol.cash(pd), "<=", pd.B))
    # domains
    for key, v in list(sol.x.items()) + list(sol.s.items()) + list(sol.q.items()) + list(sol.u.items()):
        if v < -TOL:
            rows.append(ConstraintCheck(name=f"nonneg[{key}]", lhs=v, op=">=", rhs=0, ok=False, slack=v))
    if pd.integer:
        for key, v in list(sol.x.items()) + list(sol.s.items()):
            if abs(v - round(v)) > 1e-6:
                rows.append(ConstraintCheck(name=f"integer[{key}]", lhs=v, op="int", rhs=round(v), ok=False, slack=0))
    return rows


def attach(pd: ProblemData, sol: Solution, res: OptimizationResult) -> OptimizationResult:
    rows = check(pd, sol)
    res.constraint_checks = rows
    res.binding_constraints = [c.name for c in rows if c.op == "<=" and c.ok and abs(c.slack) <= 1e-6 and c.rhs > 0]
    failed = [c.name for c in rows if not c.ok]
    if failed:
        res.warnings.append("VALIDATOR: violated constraints — " + ", ".join(failed))
    recomputed = sol.profit(pd)
    if res.objective_value is not None and abs(recomputed - res.objective_value) > 1e-3 * max(1.0, abs(recomputed)):
        res.warnings.append(f"VALIDATOR: recomputed profit {recomputed:.2f} ≠ solver objective {res.objective_value:.2f} (check cost_convention)")
    return res
