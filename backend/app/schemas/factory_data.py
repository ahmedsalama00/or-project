from typing import Any, Literal
from pydantic import BaseModel, Field


class ProductRow(BaseModel):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    unit: str = "unit"          # bottle, kg, piece ... (display only)


class MachineRow(BaseModel):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    capacity_hours: float = Field(gt=0)


class MaterialRow(BaseModel):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    unit: str = "unit"          # kg, litre, piece ... (display only)
    purchase_cost: float = Field(ge=0)
    purchase_limit: float = Field(ge=0)


class RegionRow(BaseModel):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    transport_capacity: float = Field(ge=0)


class RouteRow(BaseModel):
    product_code: str = Field(min_length=1)
    machine_code: str = Field(min_length=1)
    time_per_unit: float = Field(gt=0)
    cost_per_unit: float = Field(ge=0)


class BomRow(BaseModel):
    product_code: str = Field(min_length=1)
    material_code: str = Field(min_length=1)
    qty_per_unit: float = Field(gt=0)


class InventoryRow(BaseModel):
    item_type: Literal["product", "material"]
    item_code: str = Field(min_length=1)
    quantity: float = Field(ge=0)


class DemandRow(BaseModel):
    product_code: str = Field(min_length=1)
    region_code: str = Field(min_length=1)
    quantity: float = Field(ge=0)
    price: float = Field(ge=0)
    ship_cost: float = Field(ge=0)


class ResourceRow(BaseModel):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    unit: str = "h"
    capacity: float = Field(gt=0)
    cost_per_unit: float = Field(ge=0, default=0)


class ResourceUsageRow(BaseModel):
    product_code: str = Field(min_length=1)
    resource_code: str = Field(min_length=1)
    qty_per_unit: float = Field(gt=0)


class BudgetRow(BaseModel):
    horizon: str = Field(min_length=1)
    amount: float = Field(gt=0)


class DataSave(BaseModel):
    entity_type: str
    rows: list[dict[str, Any]]