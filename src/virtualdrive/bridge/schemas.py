"""Validação dos registradores e do escopo da API HTTP."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .errors import BridgeError


Register = Annotated[int, Field(ge=0, le=65535)]
WRITE_ADDRESSES = frozenset((100, 101, 133, 134, 684, 685))


class RegisterRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    address: Register

    @property
    def length(self) -> int:
        return 1

    @model_validator(mode="after")
    def validate_end_address(self):
        if self.address + self.length - 1 > 65535:
            raise ValueError("O intervalo ultrapassa o último endereço PDU.")
        return self

    def check_scope(self):
        if not WRITE_ADDRESSES.issuperset(range(self.address, self.address + self.length)):
            raise BridgeError("address_not_allowed")


class ReadRequest(RegisterRequest):
    count: Annotated[int, Field(ge=1, le=125)]

    @property
    def length(self) -> int:
        return self.count

    def check_scope(self):
        if self.address + self.length > 850:
            raise BridgeError("address_not_allowed")


class WriteRequest(RegisterRequest):
    value: Register


class WriteMultipleRequest(RegisterRequest):
    values: Annotated[list[Register], Field(min_length=1, max_length=123)]

    @property
    def length(self) -> int:
        return len(self.values)
