"""Testes de aceitação sem GUI do modelo representativo do inversor."""
import pytest

from virtualdrive.core.parameters import IllegalValue, Source
from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset


def advance(drive, seconds, step=0.02):
    for _ in range(round(seconds / step)):
        drive.tick(step)


def run(drive, word=0x0017, reference=4096):
    source = drive.transport
    drive.write_raw(682 if source is Source.RTU else 684,
                    [word, reference & 0xFFFF], source=source)


@pytest.mark.parametrize("preset", [Preset.RTU_READY, Preset.TCP_READY])
def test_network_start_stop(preset):
    d = DriveModel(preset)
    run(d)
    advance(d, 2)
    assert d.frequency == pytest.approx(13.2)
    assert d.store.read_raw(5) == [132]
    assert d.store.read_raw(680)[0] & 0x1302 == 0x1302
    advance(d, 3)
    assert d.frequency == pytest.approx(30)
    assert d.store.read_raw(681) == [4096]
    assert d.store.read_raw(2) == [300]
    assert d.motor.voltage == pytest.approx(110)
    assert d.motor.current > 0
    run(d, 0x0016)
    advance(d, 1)
    assert d.running
    assert d.frequency == pytest.approx(23.4)
    advance(d, 4)
    assert not d.running
    assert d.frequency == 0
    assert d.motor.current == 0
    assert d.store.read_raw(6) == [0]


def test_reverse_and_second_ramp():
    d = DriveModel(Preset.RTU_READY)
    d.write_engineering(102, 5)
    d.write_engineering(103, 2)
    run(d, 0x0037)
    advance(d, 1)
    assert d.frequency == pytest.approx(13.2)
    assert d.store.read_raw(680)[0] & 32
    advance(d, 2)
    run(d, 0x0037, -4096)
    d.tick(30*2/66)
    assert d.frequency == pytest.approx(0)
    d.tick(1)
    assert d.frequency == pytest.approx(-13.2)
    assert d.store.read_raw(680)[0] & 1024 == 0
    assert d.store.read_raw(681)[0] > 32767


def test_limits_and_configuration():
    d = DriveModel(Preset.RTU_READY)
    d.write_engineering(134, 40)
    run(d, reference=8192)
    advance(d, 11)
    assert d.frequency == 40
    run(d, 0x0014)
    d.tick(0)
    d.write_engineering(133, 50)
    run(d)
    d.tick(1)
    assert d.store.read_raw(6) == [5]
    assert d.frequency == 0


def test_general_disable_and_jog():
    d = DriveModel(Preset.RTU_READY)
    run(d, 0x001E, 4096)
    advance(d, 2)
    assert d.frequency == 5
    assert d.store.read_raw(680)[0] & 2048
    run(d, 0x001D)
    d.tick(0)
    assert d.frequency == 0
    assert not d.enabled
    assert d.motor.electrical_w == 0


def test_factory_local_and_remote_inputs():
    d = DriveModel()
    d.set_hmi(run=True)
    advance(d, 1)
    assert d.frequency == 3
    d.set_hmi(run=False)
    advance(d, 1)
    d.set_hmi(remote=True)
    d.io.set_ai(5, "V")
    d.io.set_di(1, True)
    d.io.set_di(2, True)
    advance(d, 6)
    assert d.remote
    assert d.frequency == pytest.approx(34.5)
    assert d.store.read_raw(12) == [3]
    assert d.store.read_raw(18) == [500]
    assert d.store.read_raw(13) == [3]
    assert d.io.ao_value == pytest.approx(10*34.5/66)


def test_analog_conditioning_and_network_outputs():
    d = DriveModel(Preset.RTU_READY)
    d.write_raw(233, [1], source=Source.HMI)
    d.write_engineering(234, -10)
    d.write_engineering(232, 2)
    d.io.set_ai(12, "mA")
    d.write_raw(275, [20, 20], source=Source.HMI)
    d.write_raw(251, [18], source=Source.HMI)
    d.write_raw(253, [2], source=Source.HMI)
    d.write_raw(695, [2, 16384], source=Source.RTU)
    d.tick(0)
    assert d.store.read_raw(18) == [800]
    assert d.store.read_raw(13) == [2]
    assert d.io.ao_unit == "mA"
    assert d.io.ao_value == pytest.approx(12, abs=0.001)
    assert d.store.read_raw(14) == [500]


def test_fault_latching_and_restart_interlock():
    d = DriveModel(Preset.RTU_READY)
    run(d)
    advance(d, 1)
    d.inject_fault(70)
    assert d.frequency == 0
    assert d.store.read_raw(49, 2) == [70, 70]
    assert d.store.read_raw(680)[0] & 0x8000
    d.reset_fault()
    d.tick(0)
    assert d.fault == 70
    d.clear_injection()
    d.reset_fault()
    d.tick(0)
    assert d.fault == 0
    advance(d, 1)
    assert d.frequency == 0
    run(d, 0x0016)
    d.tick(0)
    run(d)
    advance(d, 1)
    assert d.frequency > 0
    assert d.store.read_raw(50) == [70]


@pytest.mark.parametrize("preset, timeout, alarm, fault", [
    (Preset.RTU_READY, 314, 128, 228),
    (Preset.TCP_READY, 806, 149, 249),
])
def test_watchdog_and_recovery(preset, timeout, alarm, fault):
    d = DriveModel(preset)
    d.write_engineering(timeout, 1)
    run(d)
    advance(d, 2)
    assert d.alarm == 0  # não armado até receber telegrama válido
    d.notify_telegram(d.transport)
    advance(d, 1.1)
    assert d.alarm == alarm
    assert d.fault == 0
    d.notify_telegram(d.transport)
    d.tick(0)
    assert d.alarm == 0
    advance(d, 3)
    assert d.frequency == 0

    d = DriveModel(preset)
    d.write_engineering(timeout, 1)
    d.write_raw(313, [5], source=Source.HMI)
    run(d)
    d.notify_telegram(d.transport)
    advance(d, 1.1)
    assert d.fault == fault
    d.notify_telegram(d.transport)
    d.reset_fault()
    d.tick(0)
    assert d.fault == 0
    assert d.frequency == 0


@pytest.mark.parametrize("action", [0, 1, 2, 3, 4])
def test_watchdog_actions(action):
    d = DriveModel(Preset.RTU_READY)
    d.write_engineering(314, 1)
    d.write_raw(313, [action], source=Source.HMI)
    run(d)
    d.notify_telegram(Source.RTU)
    advance(d, 1.1)
    assert d.alarm == 128
    if action == 0:
        assert d.running and d.remote
    elif action == 1:
        assert d.remote and d.enabled and d.store.read_raw(682)[0] & 1 == 0
    elif action == 2:
        assert not d.enabled and d.frequency == 0
    elif action == 3:
        assert not d.remote and not d.hmi_run
    elif action == 4:
        assert not d.remote and d.hmi_run
        assert d.reference == 30


def test_exclusive_transport_and_ethernet_status():
    d = DriveModel(Preset.TCP_READY)
    d.notify_telegram(Source.TCP)
    d.tick(0)
    assert d.store.read_raw(801) == [4]  # watchdog desabilitado por padrão
    with pytest.raises(IllegalValue):
        d.write_raw(682, [23, 4096], source=Source.RTU)
    run(d)
    advance(d, 1)
    d.set_transport(Source.RTU)
    assert d.store.read_raw(684, 2) == [0, 0]
    assert not d.running
    assert d.store.read_raw(800) == [0]


def test_motor_telemetry_and_energy():
    d = DriveModel(Preset.RTU_READY)
    run(d, reference=8192)
    advance(d, 10)
    d.set_load(0)
    d.tick(0)
    no_load = d.motor
    d.set_load(1)
    d.tick(0)
    assert d.motor.current > no_load.current
    assert d.motor.rpm == pytest.approx(1720)
    assert d.motor.mechanical_w == pytest.approx(750)
    assert 0 < d.motor.power_factor <= 1
    energy = d.energy_kwh
    advance(d, 1)
    assert d.energy_kwh > energy
