"""Definições imutáveis de registradores e codificação de 16 bits.

Valores brutos são palavras de transmissão (0..65535). Valores lógicos têm sinal
quando apropriado. Valores de engenharia usam Decimal para evitar arredondamento inesperado.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from enum import Enum


class Access(str, Enum):
    READ_ONLY = "R"
    READ_WRITE = "W"
    CONFIG = "C"
    NETWORK = "N"


class Source(str, Enum):
    HMI = "hmi"
    RTU = "rtu"
    TCP = "tcp"


class ParameterError(ValueError):
    """Erro base, convertido em exceção Modbus pelos adaptadores."""


class IllegalAddress(ParameterError):
    exception_code = 2


class IllegalValue(ParameterError):
    exception_code = 3


@dataclass(frozen=True, slots=True)
class ParameterDefinition:
    address: int
    label_en: str
    label_pt: str
    access: Access
    default: int
    minimum: int = 0
    maximum: int = 65535
    scale: int = 1
    signed: bool = False
    choices: tuple[int, ...] = ()
    sources: tuple[Source, ...] = ()
    unit: str = ""
    reference: str = ""
    note: str = ""

    def __post_init__(self):
        lo, hi = (-32768, 32767) if self.signed else (0, 65535)
        if not (0 <= self.address <= 65535 and lo <= self.minimum <= self.maximum <= hi):
            raise ValueError("Invalid register definition")
        if self.scale <= 0 or not self.reference:
            raise ValueError("Scale and source reference required")
        if self.access is Access.NETWORK and not self.sources:
            raise ValueError("Network-only register requires sources")
        if self.choices and any(not self.minimum <= v <= self.maximum for v in self.choices):
            raise ValueError("Choice outside register range")
        self.validate_logical(self.default)

    @property
    def name(self) -> str:
        return f"P{self.address:04d}"

    def validate_logical(self, value: int) -> None:
        if type(value) is not int or not self.minimum <= value <= self.maximum:
            raise IllegalValue(f"{self.name}: value outside supported range")
        if self.choices and value not in self.choices:
            raise IllegalValue(f"{self.name}: unsupported option {value}")

    def decode(self, word: int) -> int:
        if type(word) is not int or not 0 <= word <= 65535:
            raise IllegalValue(f"{self.name}: expected unsigned 16-bit word")
        value = word - 65536 if self.signed and word >= 32768 else word
        self.validate_logical(value)
        return value

    def encode(self, value: int) -> int:
        self.validate_logical(value)
        return value & 0xFFFF

    def to_engineering(self, value: int) -> Decimal:
        self.validate_logical(value)
        return Decimal(value) / self.scale

    def from_engineering(self, value: Decimal | int | float | str) -> int:
        try:
            number = Decimal(str(value)) * self.scale
            if not number.is_finite():
                raise ValueError("Non-finite number")
            if number < self.minimum or number > self.maximum:
                raise ValueError("Outside range")
            logical = int(number.to_integral_value(rounding=ROUND_HALF_UP))
            if self.choices and number != logical:
                raise ValueError("Enumeration requires an integer option")
        except (InvalidOperation, ValueError, OverflowError) as exc:
            raise IllegalValue(f"{self.name}: invalid engineering value") from exc
        self.validate_logical(logical)
        return logical
