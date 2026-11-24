"""Explicit network-ready overrides; no transport is started here."""
from enum import Enum

from virtualdrive.core.parameters import Source
from virtualdrive.core.store import ParameterStore
from .catalog import CATALOG


class Preset(str, Enum):
    FACTORY = "factory"
    RTU_READY = "rtu-ready"
    TCP_READY = "tcp-ready"


def new_store(preset: Preset = Preset.FACTORY) -> ParameterStore:
    if not isinstance(preset, Preset):
        raise ValueError("Unknown preset")
    store = ParameterStore(CATALOG)
    if preset is not Preset.FACTORY:
        # Local settings are unchanged; the preset selects fixed remote.
        values = ((1, 9, 5, 2, 3, 3) if preset is Preset.RTU_READY
                  else (1, 11, 9, 4, 5, 5))
        for address, value in zip((220, 222, 226, 227, 228, 105), values):
            store.write_raw(address, [value], source=Source.HMI, stopped=True)
    return store
