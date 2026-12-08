import uuid

from sqlalchemy import String, Numeric, ForeignKey
from app.db.types import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def uuid_pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class RawMaterial(Base):
    __tablename__ = "raw_materials"

    id: Mapped[uuid.UUID] = uuid_pk()
    factory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("factory_sites.id"))
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True, default="unit")
    purchase_cost: Mapped[float] = mapped_column(Numeric(12, 2))
    purchase_limit: Mapped[float] = mapped_column(Numeric(12, 2))


class DeliveryRegion(Base):
    __tablename__ = "delivery_regions"

    id: Mapped[uuid.UUID] = uuid_pk()
    factory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("factory_sites.id"))
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    transport_capacity: Mapped[float] = mapped_column(Numeric(12, 2))


class ProductionRoute(Base):
    __tablename__ = "production_routes"

    id: Mapped[uuid.UUID] = uuid_pk()
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    machine_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("machines.id"))
    time_per_unit: Mapped[float] = mapped_column(Numeric(10, 4))
    cost_per_unit: Mapped[float] = mapped_column(Numeric(12, 2))


class BillOfMaterial(Base):
    __tablename__ = "bill_of_materials"

    id: Mapped[uuid.UUID] = uuid_pk()
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("raw_materials.id"))
    qty_per_unit: Mapped[float] = mapped_column(Numeric(12, 4))


class InventoryBalance(Base):
    __tablename__ = "inventory_balances"

    id: Mapped[uuid.UUID] = uuid_pk()
    factory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("factory_sites.id"))
    item_type: Mapped[str] = mapped_column(String(20))  # product / material
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    quantity: Mapped[float] = mapped_column(Numeric(12, 2))


class CustomerOrder(Base):
    __tablename__ = "customer_orders"

    id: Mapped[uuid.UUID] = uuid_pk()
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("delivery_regions.id"))
    quantity: Mapped[float] = mapped_column(Numeric(12, 2))
    price: Mapped[float] = mapped_column(Numeric(12, 2))
    ship_cost: Mapped[float] = mapped_column(Numeric(12, 2))


class SharedResource(Base):
    """Labour hours, electricity MWh, furnace heats, maceration tank litres ... consumed per unit produced."""
    __tablename__ = "shared_resources"

    id: Mapped[uuid.UUID] = uuid_pk()
    factory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("factory_sites.id"))
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str] = mapped_column(String(30), default="h")
    capacity: Mapped[float] = mapped_column(Numeric(14, 4))
    cost_per_unit: Mapped[float] = mapped_column(Numeric(14, 4), default=0)


class ResourceUsage(Base):
    __tablename__ = "resource_usage"

    id: Mapped[uuid.UUID] = uuid_pk()
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    resource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shared_resources.id"))
    qty_per_unit: Mapped[float] = mapped_column(Numeric(14, 6))


class Budget(Base):
    __tablename__ = "budgets"

    id: Mapped[uuid.UUID] = uuid_pk()
    factory_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("factory_sites.id"))
    horizon: Mapped[str] = mapped_column(String(50))
    amount: Mapped[float] = mapped_column(Numeric(14, 2))