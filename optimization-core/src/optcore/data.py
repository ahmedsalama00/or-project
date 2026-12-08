"""ProblemData — turns the validated OptimizationInput into plain dictionaries keyed by ids.

Every algorithm in this package (MIP, heuristic, validator, diagnostics, sensitivity) works on
ProblemData, so the mathematical notation in docs/formulation.md maps 1:1 to attribute names:

    cap[m]   t[p,m]   c[p,m]   b[p,k]   S[k]   w[k]   L[k]   d[p,r]   pi[p,r]   h[p,r]   rho[p,r]   T[r]   B
"""
from __future__ import annotations
from dataclasses import dataclass, field
from .schemas import OptimizationInput


@dataclass
class ProblemData:
    P: list[str]; M: list[str]; K: list[str]; R: list[str]
    A: list[tuple[str, str]]            # production routes (p, m)
    D: list[tuple[str, str]]            # demand pairs (p, r)
    cap: dict[str, float]               # machine hours
    t: dict[tuple[str, str], float]     # hours per unit on route (p,m)
    c: dict[tuple[str, str], float]     # conversion cost per unit on route (p,m)
    b: dict[tuple[str, str], float]     # BOM: material k per unit of p   (missing pair = 0)
    S: dict[str, float]                 # opening stock of k
    w: dict[str, float]                 # purchase price of k
    L: dict[str, float]                 # purchase limit of k
    d: dict[tuple[str, str], float]     # demand of p in r
    pi: dict[tuple[str, str], float]    # price
    h: dict[tuple[str, str], float]     # shipping cost per unit
    rho: dict[tuple[str, str], float]   # shortage penalty per unit
    T: dict[str, float]                 # transport capacity of region r
    G: dict[str, float]                 # resource capacity (labour h, MWh, heats ...)
    g: dict[tuple[str, str], float]     # resource g per unit of product p   (missing pair = 0)
    gc: dict[str, float]                # cost per resource unit
    gu: dict[str, str]                  # resource display unit
    B: float                            # budget
    shortage_allowed: bool
    conversion_only: bool
    integer: bool
    time_limit: float
    template: str = "maximize_profit_v1"
    routes_of: dict[str, list[str]] = field(default_factory=dict)    # p -> machines
    pairs_of: dict[str, list[str]] = field(default_factory=dict)     # p -> regions

    @classmethod
    def from_input(cls, inp: OptimizationInput) -> "ProblemData":
        A = [(r.product, r.machine) for r in inp.production]
        D = [(x.product, x.region) for x in inp.demand]
        pd = cls(
            P=[p.id for p in inp.products], M=[m.id for m in inp.machines], K=[k.id for k in inp.materials], R=[r.id for r in inp.regions],
            A=A, D=D,
            cap={m.id: m.capacity_hours for m in inp.machines},
            t={(r.product, r.machine): r.time_per_unit for r in inp.production},
            c={(r.product, r.machine): r.cost_per_unit for r in inp.production},
            b={(x.product, x.material): x.qty_per_unit for x in inp.bom},
            S={k.id: k.stock for k in inp.materials}, w={k.id: k.purchase_cost for k in inp.materials}, L={k.id: k.purchase_limit for k in inp.materials},
            d={(x.product, x.region): x.quantity for x in inp.demand}, pi={(x.product, x.region): x.price for x in inp.demand},
            h={(x.product, x.region): x.ship_cost for x in inp.demand}, rho={(x.product, x.region): x.shortage_penalty for x in inp.demand},
            T={r.id: r.transport_capacity for r in inp.regions}, B=inp.budget,
            G={x.id: x.capacity for x in inp.resources}, g={(x.product, x.resource): x.qty_per_unit for x in inp.resource_usage},
            gc={x.id: x.cost_per_unit for x in inp.resources}, gu={x.id: x.unit for x in inp.resources},
            shortage_allowed=inp.demand_policy == "shortage_allowed", conversion_only=inp.cost_convention == "conversion_only",
            integer=inp.integer_quantities, time_limit=inp.time_limit_seconds, template=inp.template,
        )
        for p, m in A: pd.routes_of.setdefault(p, []).append(m)
        for p, r in D: pd.pairs_of.setdefault(p, []).append(r)
        return pd

    @property
    def objective_label(self) -> str:
        return {"maximize_profit_v1": "profit", "minimize_cost_v1": "total_cost", "meet_demand_v1": "total_cost", "maximize_output_v1": "units_delivered"}[self.template]

    @property
    def objective_sense(self) -> str:
        return "min" if self.template in ("minimize_cost_v1", "meet_demand_v1") else "max"

    # --- small helpers used by several modules
    @property
    def Q(self) -> list[str]:
        return list(self.G)

    def resource_cost_per_unit(self, p: str) -> float:
        return sum(q * self.gc[r] for (pp, r), q in self.g.items() if pp == p)

    def material_cost_per_unit(self, p: str) -> float:
        """Σ_k b_pk · w_k — what one unit of p costs in purchased material (used by the heuristic's margin)."""
        return sum(q * self.w[k] for (pp, k), q in self.b.items() if pp == p)

    def bom_of(self, p: str) -> dict[str, float]:
        return {k: q for (pp, k), q in self.b.items() if pp == p and q > 0}
