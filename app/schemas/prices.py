from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Какую картинку показывать для услуги
Kind = Literal["sedan", "suv", "van", "truck", "foam", "interior"]


class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    price: int = Field(gt=0, le=100000)
    kind: Kind = "sedan"


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=60)
    price: int | None = Field(default=None, gt=0, le=100000)
    kind: Kind | None = None


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: int
    kind: str
