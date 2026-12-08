"""Baseline — greedy constructive heuristic with a local-improvement pass.

Why it exists
  1. A *fair* baseline for the report: "what a reasonable planner would do by hand" vs the MILP optimum.
  2. A fallback that still returns a feasible, validated plan when OR-Tools is not installed
     (clearly labelled `method = heuristic_fallback` with a warning).

Algorithm (greedy by unit contribution margin)
  1. For each demand pair (p, r) compute the margin per unit using the cheapest route of p:
         margin_pr = π_pr − min_m c_pm − Σ_k b_pk w_k − h_pr
     (material is priced at purchase cost; stock is a sunk cost, so this is conservative).
  2. Sort pairs by margin, descending.  Skip pairs with margin ≤ 0 unless demand must be fulfilled.
  3. For each pair, allocate one unit at a time (step = 1 for integer plans) to the cheapest route
     that still has capacity, respecting material stock + purchase limit, transport capacity and budget.
  4. Local improvement: for every unit of unmet demand, try to free hours on its machine by moving one unit
     of a *lower-margin* product to another route (route swap). Repeat while it improves profit.
Complexity O(|D| · demand · |M|) — fine for pilot sizes; replace step=1 with batch steps for large data.
"""
from __future__ import annotations
import time
from .data import ProblemData
from .solution import Solution
from .schemas import OptimizationResult


class _State:
    """Mutable residual capacities while constructing a plan."""
    def __init__(self, pd: ProblemData):
        self.pd = pd
        self.cap = dict(pd.cap); self.stock = dict(pd.S); self.bought = {k: 0.0 for k in pd.K}
        self.T = dict(pd.T); self.cash_left = pd.B; self.G = dict(pd.G)
        self.x = {key: 0.0 for key in pd.A}; self.s = {key: 0.0 for key in pd.D}

    def can_place(self, p, m, r, step):
        """Check all residual limits for `step` units of p on m shipped to r; return extra cash or None."""
        pd = self.pd
        if self.cap[m] + 1e-9 < pd.t[(p, m)] * step or self.T[r] + 1e-9 < step:
            return None
        for rr in pd.Q:
            if pd.g.get((p, rr), 0.0) * step > self.G[rr] + 1e-9: return None
        cash = (pd.c[(p, m)] + pd.h[(p, r)] + pd.resource_cost_per_unit(p)) * step
        for k, qty in pd.bom_of(p).items():
            short = max(0.0, qty * step - self.stock[k])
            if short > 0:
                if self.bought[k] + short > pd.L[k] + 1e-9: return None
                cash += short * pd.w[k]
        return cash if cash <= self.cash_left + 1e-9 else None

    def place(self, p, m, r, step, cash):
        pd = self.pd
        self.cap[m] -= pd.t[(p, m)] * step; self.T[r] -= step; self.cash_left -= cash
        for rr in pd.Q: self.G[rr] -= pd.g.get((p, rr), 0.0) * step
        for k, qty in pd.bom_of(p).items():
            need = qty * step; use = min(self.stock[k], need); self.stock[k] -= use; self.bought[k] += need - use
        self.x[(p, m)] += step; self.s[(p, r)] += step

    def remove(self, p, m, r, step):
        """Undo one placement (used by the improvement pass). Materials are returned to stock first."""
        pd = self.pd
        self.cap[m] += pd.t[(p, m)] * step; self.T[r] += step
        for rr in pd.Q: self.G[rr] += pd.g.get((p, rr), 0.0) * step
        self.cash_left += (pd.c[(p, m)] + pd.h[(p, r)] + pd.resource_cost_per_unit(p)) * step
        for k, qty in pd.bom_of(p).items():
            back = qty * step; from_bought = min(self.bought[k], back)
            self.bought[k] -= from_bought; self.cash_left += from_bought * pd.w[k]; self.stock[k] += back - from_bought
        self.x[(p, m)] -= step; self.s[(p, r)] -= step


def margins(pd: ProblemData) -> dict[tuple[str, str], float]:
    out = {}
    for (p, r) in pd.D:
        routes = pd.routes_of.get(p, [])
        if routes and pd.d[(p, r)] > 0:
            out[(p, r)] = pd.pi[(p, r)] - min(pd.c[(p, m)] for m in routes) - pd.material_cost_per_unit(p) - pd.resource_cost_per_unit(p) - pd.h[(p, r)]
    return out


def _unit_cost(pd: ProblemData, p: str, r: str) -> float:
    return min(pd.c[(p, m)] for m in pd.routes_of[p]) + pd.material_cost_per_unit(p) + pd.resource_cost_per_unit(p) + pd.h[(p, r)]


def order_pairs(pd: ProblemData) -> list[tuple[tuple[str, str], float]]:
    """Which demand pair to serve first, per template:
       profit  -> highest margin first;   cost / meet_demand -> cheapest-to-serve first (all pairs);
       output  -> fewest machine-hours per unit first (then cheapest)."""
    mg = margins(pd)
    if pd.template == "maximize_output_v1":
        return sorted(((key, mg.get(key, 0.0)) for key in mg), key=lambda kv: (min(pd.t[(kv[0][0], m)] for m in pd.routes_of[kv[0][0]]), _unit_cost(pd, *kv[0])))
    if pd.template in ("minimize_cost_v1", "meet_demand_v1"):
        return sorted(((key, mg.get(key, 0.0)) for key in mg), key=lambda kv: _unit_cost(pd, *kv[0]))
    return sorted(mg.items(), key=lambda kv: kv[1], reverse=True)


def greedy(pd: ProblemData, step: float = 1.0) -> _State:
    st = _State(pd)
    order = order_pairs(pd)
    for (p, r), margin in order:
        if pd.template == "maximize_profit_v1" and margin <= 0 and pd.shortage_allowed:
            continue
        if pd.template == "minimize_cost_v1" and pd.shortage_allowed and pd.rho[(p, r)] < _unit_cost(pd, p, r):
            continue                                                         # cheaper to pay the penalty than to serve
        remaining = pd.d[(p, r)]
        routes = sorted(pd.routes_of[p], key=lambda m: pd.c[(p, m)])          # cheapest route first
        while remaining >= step - 1e-9:
            for m in routes:
                cash = st.can_place(p, m, r, step)
                if cash is not None:
                    st.place(p, m, r, step, cash); remaining -= step; break
            else:
                break                                                          # nothing fits: move to next pair
    return st


def improve(pd: ProblemData, st: _State, step: float = 1.0, max_passes: int = 50) -> int:
    """Route-swap local search: free capacity for high-margin unmet demand by re-routing low-margin units."""
    mg = margins(pd); swaps = 0
    for _ in range(max_passes):
        improved = False
        unmet = [(mg.get(key, 0), key) for key, dem in pd.d.items() if dem - st.s[key] >= step - 1e-9 and mg.get(key, 0) > 0]
        for _, (p, r) in sorted(unmet, reverse=True):
            for m in sorted(pd.routes_of[p], key=lambda mm: pd.c[(p, mm)]):
                if st.can_place(p, m, r, step) is not None:
                    st.place(p, m, r, step, st.can_place(p, m, r, step)); improved = True; break
                # try to move one unit of a lower-margin product off machine m to another of its routes
                for (p2, m2), qty in st.x.items():
                    if m2 != m or qty < step or p2 == p: continue
                    r2 = next((rr for (pp, rr) in pd.D if pp == p2 and st.s[(pp, rr)] >= step), None)
                    if r2 is None or mg.get((p2, r2), 0) >= mg[(p, r)]: continue
                    st.remove(p2, m2, r2, step)
                    alt = next((mm for mm in pd.routes_of[p2] if mm != m and st.can_place(p2, mm, r2, step) is not None), None)
                    if alt is not None:
                        st.place(p2, alt, r2, step, st.can_place(p2, alt, r2, step))
                    cash = st.can_place(p, m, r, step)
                    if cash is not None:
                        st.place(p, m, r, step, cash); improved = True; swaps += 1; break
                    # could not use the freed space: put p2 back where it was
                    if alt is not None: st.remove(p2, alt, r2, step)
                    st.place(p2, m2, r2, step, st.can_place(p2, m2, r2, step) or 0.0)
                if improved: break
            if improved: break
        if not improved: break
    return swaps


def solve_heuristic(pd: ProblemData, method: str = "baseline_greedy") -> tuple[OptimizationResult, Solution]:
    t0 = time.time()
    step = 1.0 if pd.integer else 0.5
    st = greedy(pd, step)
    swaps = improve(pd, st, step)
    sol = Solution(x=st.x, s=st.s, q=dict(st.bought), u={key: pd.d[key] - st.s[key] for key in pd.D})
    status = "FEASIBLE"
    if not pd.shortage_allowed and any(v > 1e-9 for v in sol.u.values()):
        status = "INFEASIBLE"                        # greedy could not meet all demand (exact solver may still manage)
    res = sol.to_result(pd, status, method, solver_backend="greedy+swap", solve_time_ms=int((time.time() - t0) * 1000))
    res.diagnostics["improvement_swaps"] = swaps
    res.warnings.append("Heuristic solution — feasible but not proven optimal. Use as a baseline, not as the recommendation.")
    return res, sol
