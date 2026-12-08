"""Exact method — Mixed-Integer Linear Program solved with Google OR-Tools (pywraplp, SCIP backend).

Each `_add_*` function below implements exactly one block of docs/formulation.md and names the
constraint the same way (`capacity[M1]`, `budget`, ...). Those names are reused by the validator,
the diagnostics and the sensitivity module, so keep them in sync.

Public entry point:  solve_mip(pd: ProblemData) -> (OptimizationResult, Solution | None)
"""
from __future__ import annotations
import time
from .data import ProblemData
from .solution import Solution
from .schemas import OptimizationResult

try:
    from ortools.linear_solver import pywraplp
    ORTOOLS_AVAILABLE = True
except ImportError:                       # the package still imports; solve_mip reports ERROR
    pywraplp = None
    ORTOOLS_AVAILABLE = False

BACKENDS = ("SCIP", "CBC")                # tried in order; both ship with the ortools wheel


# ----------------------------------------------------------------------------- model building
class Model:
    """Holds the solver, the variables and the named constraints of one instance."""

    def __init__(self, pd: ProblemData, relax_integrality: bool = False):
        self.pd = pd
        self.solver = None
        for name in BACKENDS if not relax_integrality else ("GLOP",):
            self.solver = pywraplp.Solver.CreateSolver(name)
            if self.solver: self.backend = name; break
        if self.solver is None:
            raise RuntimeError("No OR-Tools backend available (tried %s)" % ", ".join(BACKENDS))
        inf = self.solver.infinity()
        integer = pd.integer and not relax_integrality
        mk = self.solver.IntVar if integer else self.solver.NumVar
        # decision variables ---------------------------------------------------------------
        self.x = {(p, m): mk(0, inf, f"x[{p},{m}]") for (p, m) in pd.A}
        self.s = {(p, r): mk(0, inf, f"s[{p},{r}]") for (p, r) in pd.D}
        self.q = {k: self.solver.NumVar(0, pd.L[k], f"q[{k}]") for k in pd.K}            # purchase[k] as a bound
        self.u = {(p, r): self.solver.NumVar(0, pd.d[(p, r)], f"u[{p},{r}]") for (p, r) in pd.D} if pd.shortage_allowed else {}
        self.cons: dict[str, object] = {}
        # constraints ----------------------------------------------------------------------
        self._add_capacity(); self._add_material_balance(); self._add_flow_balance()
        self._add_demand(); self._add_transport(); self._add_resources(); self._add_budget()
        self._set_objective()

    def _add_capacity(self):
        """capacity[m]:  Σ_p t_pm x_pm ≤ cap_m"""
        for m in self.pd.M:
            terms = [self.pd.t[(p, mm)] * self.x[(p, mm)] for (p, mm) in self.pd.A if mm == m]
            if terms:
                self.cons[f"capacity[{m}]"] = self.solver.Add(sum(terms) <= self.pd.cap[m], f"capacity[{m}]")

    def _add_material_balance(self):
        """material[k]:  Σ_p b_pk Σ_m x_pm ≤ S_k + q_k"""
        for k in self.pd.K:
            use = [self.pd.b[(p, kk)] * self.x[(p, m)] for (p, kk) in self.pd.b if kk == k for m in self.pd.routes_of.get(p, [])]
            if use:
                self.cons[f"material[{k}]"] = self.solver.Add(sum(use) <= self.pd.S[k] + self.q[k], f"material[{k}]")

    def _add_flow_balance(self):
        """balance[p]:  Σ_r s_pr ≤ Σ_m x_pm   (ship no more than produced)"""
        for p in self.pd.P:
            shipped = [self.s[(p, r)] for r in self.pd.pairs_of.get(p, [])]
            made = [self.x[(p, m)] for m in self.pd.routes_of.get(p, [])]
            if shipped:
                self.cons[f"balance[{p}]"] = self.solver.Add(sum(shipped) <= (sum(made) if made else 0), f"balance[{p}]")

    def _add_demand(self):
        """demand[p,r]:  s_pr + u_pr = d_pr   (shortage allowed)   |   s_pr = d_pr   (must fulfil)"""
        for (p, r), dem in self.pd.d.items():
            lhs = self.s[(p, r)] + (self.u[(p, r)] if self.pd.shortage_allowed else 0)
            self.cons[f"demand[{p},{r}]"] = self.solver.Add(lhs == dem, f"demand[{p},{r}]")

    def _add_transport(self):
        """transport[r]:  Σ_p s_pr ≤ T_r"""
        for r in self.pd.R:
            terms = [self.s[(p, rr)] for (p, rr) in self.pd.D if rr == r]
            if terms:
                self.cons[f"transport[{r}]"] = self.solver.Add(sum(terms) <= self.pd.T[r], f"transport[{r}]")

    def _add_resources(self):
        """resource[g]:  Σ_p g_pg Σ_m x_pm ≤ G_g   (labour hours, MWh, furnace heats, tank litres ...)"""
        for r in self.pd.Q:
            use = [self.pd.g[(p, rr)] * self.x[(p, m)] for (p, rr) in self.pd.g if rr == r for m in self.pd.routes_of.get(p, [])]
            if use:
                self.cons[f"resource[{r}]"] = self.solver.Add(sum(use) <= self.pd.G[r], f"resource[{r}]")

    def _resource_cost(self):
        return sum(self.pd.gc[rr] * self.pd.g[(p, rr)] * self.x[(p, m)] for (p, rr) in self.pd.g for m in self.pd.routes_of.get(p, []) if self.pd.gc[rr])

    def _cash(self):
        return (sum(self.pd.c[k] * v for k, v in self.x.items()) + sum(self.pd.w[k] * v for k, v in self.q.items())
                + sum(self.pd.h[k] * v for k, v in self.s.items()) + self._resource_cost())

    def _add_budget(self):
        """budget:  Σ c_pm x_pm + Σ w_k q_k + Σ h_pr s_pr ≤ B"""
        self.cons["budget"] = self.solver.Add(self._cash() <= self.pd.B, "budget")

    def _set_objective(self):
        """maximize_profit_v1 : max revenue − conversion − purchases(if conversion_only) − transport − penalty
           minimize_cost_v1  : min conversion + purchases + transport + penalty      (serve demand at least cost)
           meet_demand_v1    : same as minimize_cost with demand_policy forced to must_fulfil (feasibility question)
           maximize_output_v1: max Σ units delivered (ties broken by lower cost: −1e-6·cash)"""
        revenue = sum(self.pd.pi[k] * v for k, v in self.s.items())
        conv = sum(self.pd.c[k] * v for k, v in self.x.items()) + self._resource_cost()
        ship = sum(self.pd.h[k] * v for k, v in self.s.items())
        purch = sum(self.pd.w[k] * v for k, v in self.q.items())
        pen = sum(self.pd.rho[k] * v for k, v in self.u.items()) if self.u else 0
        t = self.pd.template
        if t in ("minimize_cost_v1", "meet_demand_v1"):
            self.solver.Minimize(conv + purch + ship + pen)
        elif t == "maximize_output_v1":
            self.solver.Maximize(sum(self.s.values()) - 1e-6 * (conv + purch + ship))
        else:
            self.solver.Maximize(revenue - conv - ship - pen - (purch if self.pd.conversion_only else 0))

    def extract(self) -> Solution:
        val = lambda v: v.solution_value()
        return Solution(x={k: val(v) for k, v in self.x.items()}, s={k: val(v) for k, v in self.s.items()},
                        q={k: val(v) for k, v in self.q.items()}, u={k: val(v) for k, v in self.u.items()})


# ----------------------------------------------------------------------------- solving
def _map_status(solver, raw, time_limit_s: float) -> str:
    table = {pywraplp.Solver.OPTIMAL: "OPTIMAL", pywraplp.Solver.FEASIBLE: "FEASIBLE",
             pywraplp.Solver.INFEASIBLE: "INFEASIBLE", pywraplp.Solver.UNBOUNDED: "UNBOUNDED"}
    status = table.get(raw, "ERROR")
    if status == "FEASIBLE" and solver.wall_time() >= 0.98 * time_limit_s * 1000:
        status = "TIME_LIMIT"
    return status


def solve_mip(pd: ProblemData) -> tuple[OptimizationResult, Solution | None]:
    """Build and solve the MILP. Returns the result (status, objective, plan, warnings) and the Solution
    (None when INFEASIBLE/UNBOUNDED/ERROR). Constraint checks are added by the caller via validator.py."""
    if not ORTOOLS_AVAILABLE:
        return OptimizationResult(status="ERROR", method="ortools_mip", error="ortools is not installed — pip install ortools"), None
    t0 = time.time()
    try:
        model = Model(pd)
    except Exception as e:
        return OptimizationResult(status="ERROR", method="ortools_mip", error=str(e)), None
    model.solver.SetTimeLimit(int(pd.time_limit * 1000))
    raw = model.solver.Solve()
    status = _map_status(model.solver, raw, pd.time_limit)
    meta = dict(solver_backend=model.backend, solve_time_ms=int((time.time() - t0) * 1000))
    if status in ("OPTIMAL", "FEASIBLE", "TIME_LIMIT"):
        sol = model.extract()
        res = sol.to_result(pd, status, "ortools_mip", objective_value=round(sol.objective(pd), 6), **meta)
        if status != "OPTIMAL":
            bound = model.solver.Objective().BestBound()
            gap = abs(bound - res.objective_value) / max(1.0, abs(res.objective_value))
            res.diagnostics["best_bound"] = round(bound, 2); res.diagnostics["relative_gap"] = round(gap, 4)
            res.warnings.append(f"Optimality not proven ({status}); relative gap {gap:.2%}. Increase time_limit_seconds for a proof.")
        return res, sol
    res = OptimizationResult(status=status, method="ortools_mip", **meta)
    if status == "ERROR":
        res.error = f"solver returned raw status {raw}"
    return res, None
