"""Domain types. Validation lives in the types themselves (newtype style)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

UserId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{2,31}$")]
"""A user identifier: lowercase, starts with a letter, 3-32 chars. Rejects paths like ``../x``."""

OrderId = Annotated[int, Field(ge=1)]
"""A positive order identifier."""


class Order(BaseModel):
    """An immutable customer order."""

    model_config = ConfigDict(frozen=True)

    id: OrderId
    owner: UserId
    item: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    quantity: Annotated[int, Field(ge=1)]
    total_jpy: Annotated[int, Field(ge=0)]
