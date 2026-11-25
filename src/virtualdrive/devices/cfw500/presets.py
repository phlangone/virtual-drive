"""Sobrescritas explícitas para terminais e rede; nenhum transporte inicia aqui."""
from enum import Enum

from virtualdrive.core.parameters import Source
from virtualdrive.core.store import ParameterStore
from .catalog import CATALOG


class Preset(str, Enum):
    FACTORY = "factory"
    RTU_READY = "rtu-ready"
    TCP_READY = "tcp-ready"
    IO_READY = "io-ready"


def new_store(preset: Preset = Preset.FACTORY) -> ParameterStore:
    if not isinstance(preset, Preset):
        raise ValueError("Unknown preset")
    store = ParameterStore(CATALOG)
    if preset is not Preset.FACTORY:
        # Configurações locais permanecem; perfil seleciona remoto fixo.
        values = {
            Preset.RTU_READY: (1, 9, 5, 2, 3, 3),
            Preset.TCP_READY: (1, 11, 9, 4, 5, 5),
            Preset.IO_READY: (1, 1, 4, 1, 2, 0),
        }[preset]
        for address, value in zip((220, 222, 226, 227, 228, 105), values):
            store.write_raw(address, [value], source=Source.HMI, stopped=True)
    if preset is Preset.IO_READY:
        # Mapeamento explícito de terminais; primeira rampa, referência e realimentação 0–10 V.
        for address, value in ((231,0),(233,0),(251,2),(253,0),
                               (263,1),(264,8),(265,20),(266,10),(275,13),(276,2)):
            store.write_raw(address,[value],source=Source.HMI,stopped=True)
    return store
