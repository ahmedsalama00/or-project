import uuid
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, model_validator


class RunCreate(BaseModel):
    """Create an optimization run. The manager's confirmation is mandatory:
    either `confirmed: true` or a `confirmed_input_id` (AI session confirmed via /assistant/confirm).

    Input resolution order:
      1. confirmed_input_id  -> payload frozen by /assistant/confirm (+ overrides on top)
      2. payload with optimizer tables (has "products") -> used as-is (+ overrides)
      3. otherwise -> payload is built from the factory tables (+ overrides)

    `scenario_name`, `method` and `overrides` may be given top-level or, for backward compatibility with the
    first frontend version, inside `payload` ({"scenario_name", "method", "overrides"}).
    overrides: budget, demand_policy (shortage_allowed|must_fulfil), shortage_penalty, machine_capacity {code: hours},
               demand_scale, cost_convention, horizon_label, time_limit_seconds
    """
    factory_id: uuid.UUID
    confirmed: bool = False
    confirmed_input_id: Optional[uuid.UUID] = None
    template: Optional[Literal["maximize_profit_v1", "minimize_cost_v1", "maximize_output_v1", "meet_demand_v1"]] = None
    payload: dict[str, Any] = Field(default_factory=dict)
    scenario_name: str = ""
    method: Literal["auto", "ortools", "baseline"] = "auto"
    overrides: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def _lift_legacy_payload_keys(self):
        p = dict(self.payload or {})
        m = p.pop("method", None)
        if m in ("auto", "ortools", "baseline"):
            self.method = m
        if "scenario_name" in p:
            self.scenario_name = str(p.pop("scenario_name") or "") or self.scenario_name
        if "overrides" in p:
            ov = p.pop("overrides") or {}
            self.overrides = {**ov, **(self.overrides or {})}
        self.payload = p
        return self


class CompareRequest(BaseModel):
    run_ids: list[uuid.UUID] = Field(min_length=2)


class ExportRequest(BaseModel):
    format: str = "csv"
