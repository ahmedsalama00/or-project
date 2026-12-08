"""Solution — a plain-number plan (no solver objects) + the derivation of all reported figures.

    Solution.x[(p,m)]  units produced     Solution.s[(p,r)]  units shipped
    Solution.q[k]      kg purchased       Solution.u[(p,r)]  unmet demand

`to_result()` turns a Solution into the OptimizationResult contract: financials, utilization,
material usage.  Constraint checks are added by validator.py (kept separate on purpose).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from .data import ProblemData
from .schemas import OptimizationResult, PlanLine, Shipment, MaterialUsage, Utilization, Financials, ResourceUse


@dataclass
class Solution:
    x: dict[tuple[str, str], float]
    s: dict[tuple[str, str], float]
    q: dict[str, float]
    u: dict[tuple[str, str], float] = field(default_factory=dict)

    # ---- derived quantities (pure arithmetic on the plan; the validator re-uses these)
    def produced(self, pd: ProblemData, p: str) -> float:
        return sum(v for (pp, _), v in self.x.items() if pp == p)

    def hours_used(self, pd: ProblemData, m: str) -> float:
        return sum(pd.t[(p, mm)] * v for (p, mm), v in self.x.items() if mm == m)

    def material_consumed(self, pd: ProblemData, k: str) -> float:
        return sum(pd.b.get((p, k), 0.0) * self.produced(pd, p) for p in pd.P)

    def shipped_to(self, pd: ProblemData, r: str) -> float:
        return sum(v for (_, rr), v in self.s.items() if rr == r)

    def revenue(self, pd):      return sum(pd.pi[key] * v for key, v in self.s.items())
    def conv_cost(self, pd):    return sum(pd.c[key] * v for key, v in self.x.items())
    def purchase_cost(self, pd):return sum(pd.w[k] * v for k, v in self.q.items())
    def ship_cost(self, pd):    return sum(pd.h[key] * v for key, v in self.s.items())
    def resource_used(self, pd: ProblemData, r: str) -> float:
        return sum(pd.g.get((p, r), 0.0) * self.produced(pd, p) for p in pd.P)
    def resource_cost(self, pd): return sum(pd.gc[r] * self.resource_used(pd, r) for r in pd.Q)
    def penalty(self, pd):      return sum(pd.rho[key] * v for key, v in self.u.items()) if pd.shortage_allowed else 0.0
    def cash(self, pd):         return self.conv_cost(pd) + self.purchase_cost(pd) + self.ship_cost(pd) + self.resource_cost(pd)

    def profit(self, pd: ProblemData) -> float:
        """Objective as defined in docs/formulation.md (respects cost_convention)."""
        p = self.revenue(pd) - self.conv_cost(pd) - self.ship_cost(pd) - self.resource_cost(pd) - self.penalty(pd)
        return p - self.purchase_cost(pd) if pd.conversion_only else p

    def total_cost(self, pd: ProblemData) -> float:
        """cash spent + shortage penalty (what minimize_cost minimises)."""
        return self.cash(pd) + self.penalty(pd)

    def units_delivered(self, pd: ProblemData) -> float:
        return sum(self.s.values())

    def objective(self, pd: ProblemData) -> float:
        lbl = pd.objective_label
        return self.profit(pd) if lbl == "profit" else self.total_cost(pd) if lbl == "total_cost" else self.units_delivered(pd)

    def to_result(self, pd: ProblemData, status: str, method: str, **meta) -> OptimizationResult:
        res = OptimizationResult(status=status, method=method, **meta)
        res.production_plan = [PlanLine(product=p, machine=m, quantity=round(v, 6)) for (p, m), v in self.x.items()]
        res.shipments = [Shipment(product=p, region=r, quantity=round(v, 6), demand=pd.d[(p, r)],
                                  unmet=round(self.u.get((p, r), max(0.0, pd.d[(p, r)] - v)), 6)) for (p, r), v in self.s.items()]
        res.material_usage = [MaterialUsage(material=k, consumed=round(self.material_consumed(pd, k), 6),
                                            from_stock=round(min(self.material_consumed(pd, k), pd.S[k]), 6),
                                            purchased=round(self.q.get(k, 0.0), 6), purchase_limit=pd.L[k]) for k in pd.K]
        res.utilization = [Utilization(machine=m, used_hours=round(self.hours_used(pd, m), 4), capacity_hours=pd.cap[m],
                                       pct=round(100 * self.hours_used(pd, m) / pd.cap[m], 2) if pd.cap[m] > 0 else 0.0) for m in pd.M]
        res.resource_use = [ResourceUse(resource=r, unit=pd.gu[r], used=round(self.resource_used(pd, r), 4), capacity=pd.G[r],
                                        pct=round(100 * self.resource_used(pd, r) / pd.G[r], 2) if pd.G[r] > 0 else 0.0,
                                        cost=round(pd.gc[r] * self.resource_used(pd, r), 2)) for r in pd.Q]
        cash = self.cash(pd)
        res.financials = Financials(revenue=round(self.revenue(pd), 2), production_cost=round(self.conv_cost(pd), 2),
                                    material_purchase_cost=round(self.purchase_cost(pd), 2), transport_cost=round(self.ship_cost(pd), 2), resource_cost=round(self.resource_cost(pd), 2),
                                    shortage_penalty=round(self.penalty(pd), 2), profit=round(self.profit(pd), 2), cash_spent=round(cash, 2),
                                    budget=pd.B, budget_used_pct=round(100 * cash / pd.B, 2) if pd.B > 0 else 0.0)
        res.objective_label = pd.objective_label; res.objective_sense = pd.objective_sense; res.template = pd.template
        if res.objective_value is None:
            res.objective_value = round(self.objective(pd), 2)
        return res

    @classmethod
    def from_result(cls, pd: ProblemData, res: OptimizationResult) -> "Solution":
        """Rebuild a Solution from a stored result (used by the validator on any result, e.g. a tampered one)."""
        return cls(x={(l.product, l.machine): l.quantity for l in res.production_plan},
                   s={(l.product, l.region): l.quantity for l in res.shipments},
                   q={m.material: m.purchased for m in res.material_usage},
                   u={(l.product, l.region): l.unmet for l in res.shipments})
