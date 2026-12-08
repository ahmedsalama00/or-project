import uuid
from pydantic import BaseModel, Field, ConfigDict


class FactoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    currency: str = "EGP"
    industry: str = "custom"    # perfume | steel | custom (see GET /api/v1/industries)


class FactoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    factory_id: uuid.UUID = Field(validation_alias="id")
    name: str
    currency: str
    industry: str = "custom"