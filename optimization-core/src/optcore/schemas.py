"""Typed contracts for the optimization core (mirrors docs/contracts/*.schema.json)."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator

Status = Literal["OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNBOUNDED", "TIME_LIMIT", "ERROR"]


class Product(BaseModel):
    id: str
    name: str = ""
    unit: str = "unit"


class Machine(BaseModel):
    id: str
    name: str = ""
    capacity_hours: float = Field(ge=0)


class Material(BaseModel):
    id: str
    name: str = ""
    unit: str = "kg"
    stock: float = Field(ge=0, default=0)
    purchase_cost: float = Field(ge=0)
    purchase_limit: float = Field(ge=0, default=0)


class Region(BaseModel):
    id: str
    name: str = ""
    transport_capacity: float = Field(ge=0)


class Route(BaseModel):
    product: str
    machine: str
    time_per_unit: float = Field(gt=0)   # hours per unit
    cost_per_unit: float = Field(ge=0)   # conversion cost (see cost_convention)


class BomLine(BaseModel):
    product: str
    material: str
    qty_per_unit: float = Field(ge=0)


class DemandLine(BaseModel):
    product: str
    region: str
    quantity: float = Field(ge=0)
    price: float = Field(ge=0)
    ship_cost: float = Field(ge=0, default=0)
    shortage_penalty: float = Field(ge=0, default=0)


class Resource(BaseModel):
    """A shared capacity that production consumes besides machine time: labour hours, electricity (MWh),
    furnace heats, maceration-tank litres, QC lab hours, compressed air ... Anything with 'X per unit' and a period limit."""
    id: str
    name: str = ""
    unit: str = "h"
    capacity: float = Field(ge=0)          # available per planning period
    cost_per_unit: float = Field(ge=0, default=0)   # variable cost of using one unit (e.g. EGP per MWh); counted in cash & objective


class ResourceUsage(BaseModel):
    product: str
    resource: str
    qty_per_unit: float = Field(ge=0)      # resource units consumed per product unit (any route)


class OptimizationInput(BaseModel):
    template: Literal["maximize_profit_v1", "minimize_cost_v1", "maximize_output_v1", "meet_demand_v1"] = "maximize_profit_v1"
    model_version: str = "1.0.0"
    currency: str = "EGP"
    horizon_label: str = "week"
    demand_policy: Literal["must_fulfil", "shortage_allowed"] = "shortage_allowed"
    cost_convention: Literal["conversion_only", "includes_materials"] = "conversion_only"
    products: list[Product]
    machines: list[Machine]
    materials: list[Material]
    regions: list[Region]
    production: list[Route]
    bom: list[BomLine]
    demand: list[DemandLine]
    resources: list[Resource] = []
    resource_usage: list[ResourceUsage] = []
    budget: float = Field(ge=0)
    time_limit_seconds: float = Field(gt=0, default=30)
    integer_quantities: bool = True

    @model_validator(mode="after")
    def _refs(self):
        if self.template == "meet_demand_v1":
            self.demand_policy = "must_fulfil"      # the question IS "can all demand be met within budget?"
        p = {x.id for x in self.products}
        m = {x.id for x in self.machines}
        k = {x.id for x in self.materials}
        r = {x.id for x in self.regions}
        for x in self.production:
            if x.product not in p: raise ValueError(f"production: unknown product {x.product}")
            if x.machine not in m: raise ValueError(f"production: unknown machine {x.machine}")
        for x in self.bom:
            if x.product not in p: raise ValueError(f"bom: unknown product {x.product}")
            if x.material not in k: raise ValueError(f"bom: unknown material {x.material}")
        for x in self.demand:
            if x.product not in p: raise ValueError(f"demand: unknown product {x.product}")
            if x.region not in r: raise ValueError(f"demand: unknown region {x.region}")
        rs = {x.id for x in self.resources}
        for x in self.resource_usage:
            if x.product not in p: raise ValueError(f"resource_usage: unknown product {x.product}")
            if x.resource not in rs: raise ValueError(f"resource_usage: unknown resource {x.resource}")
        if len({(x.product, x.resource) for x in self.resource_usage}) != len(self.resource_usage):
            raise ValueError("duplicate resource_usage line")
        if not self.production: raise ValueError("at least one production route is required")
        if len({(x.product, x.machine) for x in self.production}) != len(self.production):
            raise ValueError("duplicate production route")
        if len({(x.product, x.material) for x in self.bom}) != len(self.bom):
            raise ValueError("duplicate bom line")
        if len({(x.product, x.region) for x in self.demand}) != len(self.demand):
            raise ValueError("duplicate demand line")
        return self


class PlanLine(BaseModel):
    product: str
    machine: str
    quantity: float


class MaterialUsage(BaseModel):
    material: str
    consumed: float
    from_stock: float
    purchased: float
    purchase_limit: float


class Shipment(BaseModel):
    product: str
    region: str
    quantity: float
    demand: float
    unmet: float


class Financials(BaseModel):
    revenue: float = 0
    production_cost: float = 0
    material_purchase_cost: float = 0
    transport_cost: float = 0
    resource_cost: float = 0
    shortage_penalty: float = 0
    profit: float = 0
    cash_spent: float = 0
    budget: float = 0
    budget_used_pct: float = 0


class Utilization(BaseModel):
    machine: str
    used_hours: float
    capacity_hours: float
    pct: float


class ResourceUse(BaseModel):
    resource: str
    unit: str
    used: float
    capacity: float
    pct: float
    cost: float


class ConstraintCheck(BaseModel):
    name: str
    lhs: float
    op: str
    rhs: float
    ok: bool
    slack: float


class OptimizationResult(BaseModel):
    status: Status
    template: str = "maximize_profit_v1"
    model_version: str = "1.0.0"
    method: str = "ortools_mip"           # ortools_mip | baseline_greedy | heuristic_fallback
    solver_backend: Optional[str] = None
    objective_value: Optional[float] = None
    objective_label: str = "profit"          # profit | total_cost | units_delivered
    objective_sense: str = "max"             # max | min
    production_plan: list[PlanLine] = []
    material_usage: list[MaterialUsage] = []
    shipments: list[Shipment] = []
    financials: Financials = Financials()
    utilization: list[Utilization] = []
    resource_use: list[ResourceUse] = []
    constraint_checks: list[ConstraintCheck] = []
    binding_constraints: list[str] = []
    warnings: list[str] = []
    diagnostics: dict = {}
    solve_time_ms: int = 0
    error: Optional[str] = None
