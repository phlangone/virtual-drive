"""Armazenamento esparso de parâmetros; uma thread proprietária serializa todos os acessos."""
from collections.abc import Iterable, Mapping
from types import MappingProxyType

from .parameters import Access, IllegalAddress, IllegalValue, ParameterDefinition, Source


class ParameterStore:
    def __init__(self, definitions: Iterable[ParameterDefinition]):
        catalog = {}
        for definition in definitions:
            if definition.address in catalog:
                raise ValueError(f"Duplicate address: {definition.address}")
            catalog[definition.address] = definition
        self.definitions = MappingProxyType(catalog)
        self._values = {a: d.default for a, d in catalog.items()}

    def definition(self, address: int) -> ParameterDefinition:
        if type(address) is not int or address not in self.definitions:
            raise IllegalAddress(f"Unmapped register: {address}")
        return self.definitions[address]

    def reset(self) -> None:
        """Restaurar padrões do catálogo; chamador controla o ciclo de vida."""
        self._values = {a: d.default for a, d in self.definitions.items()}

    def _span(self, address: int, count: int) -> list[ParameterDefinition]:
        if type(address) is not int or not 0 <= address <= 65535:
            raise IllegalAddress("Invalid start address")
        if type(count) is not int or not 1 <= count <= 65536:
            raise IllegalValue("Invalid register count")
        if address + count > 65536:
            raise IllegalAddress("Address span exceeds register space")
        return [self.definition(a) for a in range(address, address + count)]

    def read_raw(self, address: int, count: int = 1) -> list[int]:
        return [d.encode(self._values[d.address]) for d in self._span(address, count)]

    def read_engineering(self, address: int):
        d = self.definition(address)
        return d.to_engineering(self._values[address])

    @staticmethod
    def _authorize(d: ParameterDefinition, source: Source, stopped: bool) -> None:
        if not isinstance(source, Source):
            raise IllegalValue("Invalid write source")
        if d.access is Access.READ_ONLY:
            raise IllegalValue(f"{d.name}: read-only")
        if d.access is Access.CONFIG and not stopped:
            raise IllegalValue(f"{d.name}: drive must be stopped")
        if d.access is Access.NETWORK and source not in d.sources:
            raise IllegalValue(f"{d.name}: invalid command source")

    def write_raw(self, address: int, words: Iterable[int], *, source: Source,
                  stopped: bool) -> None:
        """Validar toda a escrita contígua antes de confirmar valores."""
        words = tuple(words)
        definitions = self._span(address, len(words))
        staged = {}
        for d, word in zip(definitions, words):
            self._authorize(d, source, stopped)
            staged[d.address] = d.decode(word)
        self._values.update(staged)

    def write_engineering(self, address: int, value, *, source: Source,
                          stopped: bool) -> None:
        d = self.definition(address)
        self._authorize(d, source, stopped)
        self._values[address] = d.from_engineering(value)

    def publish(self, values: Mapping[int, int]) -> None:
        """Atualização de telemetria exclusiva do modelo, com inteiros lógicos (não brutos)."""
        staged = {}
        for address, value in values.items():
            d = self.definition(address)
            if d.access is not Access.READ_ONLY:
                raise IllegalValue(f"{d.name}: not a telemetry register")
            d.validate_logical(value)
            staged[address] = value
        self._values.update(staged)
