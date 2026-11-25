from decimal import Decimal

import pytest

from virtualdrive.core.parameters import IllegalAddress, IllegalValue, Source
from virtualdrive.core.store import ParameterStore
from virtualdrive.devices.cfw500.catalog import CATALOG, MOTOR_POWER_KW, PENDING
from virtualdrive.devices.cfw500.presets import Preset, new_store


@pytest.fixture
def store():
    return new_store()


def write(store, address, *words, source=Source.RTU, stopped=True):
    store.write_raw(address, words, source=source, stopped=stopped)


def test_catalog_is_unique_and_pending_is_not_exposed():
    assert len({d.address for d in CATALOG}) == len(CATALOG)
    assert not {d.address for d in CATALOG}.intersection(PENDING)


@pytest.mark.parametrize("definition", CATALOG, ids=lambda d: d.name)
def test_default_round_trip(definition):
    assert definition.decode(definition.encode(definition.default)) == definition.default
    assert definition.label_en and definition.label_pt and definition.reference


def test_factory_values(store):
    assert store.read_raw(100, 4) == [100] * 4
    assert store.read_engineering(100) == Decimal("10")
    assert store.read_raw(263, 4) == [1, 8, 20, 10]
    assert store.read_raw(275, 2) == [13, 2]
    assert store.read_raw(308) == [1]
    assert store.read_raw(310, 5) == [1, 1, 2, 1, 0]
    assert store.read_raw(403, 2) == [60, 5]
    assert MOTOR_POWER_KW[5] == 0.75


def test_scaled_write(store):
    store.write_engineering(100, "5.5", source=Source.HMI, stopped=True)
    assert store.read_raw(100) == [55]
    assert store.read_engineering(100) == Decimal("5.5")


def test_signed_word(store):
    write(store, 683, 0xF000)
    assert store.read_raw(683) == [0xF000]
    assert store.read_engineering(683) == -4096
    write(store, 683, 0x8000)
    assert store.read_engineering(683) == -32768


@pytest.mark.parametrize("source", [Source.TCP, Source.HMI])
def test_serial_word_rejects_other_sources(store, source):
    with pytest.raises(IllegalValue) as error:
        write(store, 682, 23, source=source)
    assert error.value.exception_code == 3


def test_tcp_word_and_shared_network_outputs(store):
    write(store, 684, 23, 4096, source=Source.TCP)
    assert store.read_raw(684, 2) == [23, 4096]
    with pytest.raises(IllegalValue):
        write(store, 684, 23)
    for source in (Source.RTU, Source.TCP):
        write(store, 695, 3, source=source)
        assert store.read_raw(695) == [3]


def test_read_only(store):
    with pytest.raises(IllegalValue):
        write(store, 680, 1)
    store.publish({680: 0x1302, 681: -4096})
    assert store.read_raw(680, 2) == [0x1302, 0xF000]


def test_configuration_requires_stopped(store):
    with pytest.raises(IllegalValue):
        write(store, 220, 1, stopped=False)
    write(store, 100, 50, stopped=False)
    assert store.read_raw(100) == [50]


def test_invalid_enum_and_range(store):
    with pytest.raises(IllegalValue):
        write(store, 221, 12)
    with pytest.raises(IllegalValue):
        write(store, 100, 0)
    with pytest.raises(IllegalValue):
        write(store, 100, 65536)


def test_fractional_enum_rejected(store):
    with pytest.raises(IllegalValue):
        store.write_engineering(220, "1.2", source=Source.HMI, stopped=True)


def test_sparse_address(store):
    with pytest.raises(IllegalAddress) as error:
        store.read_raw(103, 3)
    assert error.value.exception_code == 2
    with pytest.raises(IllegalAddress):
        write(store, 807, 1)


def test_batch_is_atomic(store):
    with pytest.raises(IllegalValue):
        write(store, 100, 50, 0)
    assert store.read_raw(100, 2) == [100, 100]
    with pytest.raises(IllegalValue):
        write(store, 682, 23, 4096, 1)
    assert store.read_raw(682, 3) == [0, 0, 0]


def test_model_publish_is_atomic(store):
    with pytest.raises(IllegalValue):
        store.publish({5: 300, 100: 500})
    assert store.read_raw(5) == [0]


@pytest.mark.parametrize("preset, expected", [
    (Preset.RTU_READY, (1, 9, 5, 2, 3, 3)),
    (Preset.IO_READY, (1, 1, 4, 1, 2, 0)),
    (Preset.TCP_READY, (1, 11, 9, 4, 5, 5)),
])
def test_ready_presets(preset, expected):
    store = new_store(preset)
    assert tuple(store.read_raw(a)[0] for a in (220, 222, 226, 227, 228, 105)) == expected
    assert store.read_raw(221) == [0]
    store.reset()
    assert store.read_raw(220) == [2]


def test_duplicate_definition_rejected():
    with pytest.raises(ValueError):
        ParameterStore([CATALOG[0], CATALOG[0]])
