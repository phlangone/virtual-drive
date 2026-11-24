"""Exercise actual PyModbus request PDUs against the model-backed context."""
import asyncio

import pytest
from pymodbus.constants import ExcCodes
from pymodbus.exceptions import NoSuchIdException
from pymodbus.pdu.register_message import (
    ReadHoldingRegistersRequest, ReadInputRegistersRequest,
    WriteMultipleRegistersRequest, WriteSingleRegisterRequest,
)

from virtualdrive.core.parameters import Source
from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset
from virtualdrive.protocols.modbus import AddressedContext, restrict_functions
from virtualdrive.protocols.rtu import SerialSettings


def request(context, pdu):
    return asyncio.run(restrict_functions(False, pdu).update_datastore(context[pdu.dev_id]))


@pytest.fixture
def drive_context():
    drive = DriveModel(Preset.RTU_READY)
    return drive, AddressedContext(drive, 1, Source.RTU)


def test_read_write_and_zero_based_address(drive_context):
    drive, context = drive_context
    result = request(context, WriteSingleRegisterRequest(dev_id=1, address=100, registers=[50]))
    assert not result.isError()
    assert result.address == 100 and result.registers == [50]
    result = request(context, ReadHoldingRegistersRequest(dev_id=1, address=100, count=2))
    assert result.registers == [50, 100]
    result = request(context, WriteMultipleRegistersRequest(dev_id=1, address=682, registers=[23, 4096]))
    assert not result.isError()
    for _ in range(250):
        drive.tick(0.02)
    result = request(context, ReadHoldingRegistersRequest(dev_id=1, address=680, count=2))
    assert result.registers[0] & 0x1302 == 0x1302
    assert result.registers[1] == 4096


@pytest.mark.parametrize("pdu,code", [
    (ReadHoldingRegistersRequest(dev_id=1, address=807, count=1), ExcCodes.ILLEGAL_ADDRESS),
    (ReadHoldingRegistersRequest(dev_id=1, address=103, count=3), ExcCodes.ILLEGAL_ADDRESS),
    (ReadHoldingRegistersRequest(dev_id=1, address=100, count=126), ExcCodes.ILLEGAL_VALUE),
    (WriteSingleRegisterRequest(dev_id=1, address=680, registers=[1]), ExcCodes.ILLEGAL_VALUE),
    (WriteSingleRegisterRequest(dev_id=1, address=100, registers=[0]), ExcCodes.ILLEGAL_VALUE),
    (WriteSingleRegisterRequest(dev_id=1, address=684, registers=[23]), ExcCodes.ILLEGAL_VALUE),
    (WriteMultipleRegistersRequest(dev_id=1, address=100, registers=[50, 0]), ExcCodes.ILLEGAL_VALUE),
    (ReadInputRegistersRequest(dev_id=1, address=5, count=1), ExcCodes.ILLEGAL_FUNCTION),
])
def test_modbus_exceptions(drive_context, pdu, code):
    drive, context = drive_context
    response = request(context, pdu)
    assert response.isError() and response.exception_code == code
    assert drive.store.read_raw(100, 2) == [100, 100]


def test_wrong_address_and_pause_do_not_refresh_watchdog(drive_context):
    drive, context = drive_context
    drive.write_engineering(314, 1)
    pdu = WriteMultipleRegistersRequest(dev_id=1, address=682, registers=[23, 4096])
    assert not request(context, pdu).isError()
    context.paused = True
    with pytest.raises(NoSuchIdException):
        request(context, pdu)
    drive.tick(1.1)
    assert drive.alarm == 128
    context.paused = False
    with pytest.raises(NoSuchIdException):
        _ = context[2]
    assert drive.alarm == 128
    request(context, ReadHoldingRegistersRequest(dev_id=1, address=680, count=1))
    assert drive.alarm == 0


def test_serial_config():
    drive = DriveModel(Preset.RTU_READY)
    settings = SerialSettings.from_drive(drive, "COM3")
    assert (settings.unit_id, settings.baudrate, settings.parity, settings.stopbits) == (1, 19200, "E", 1)
    drive.write_engineering(308, 9)
    drive.write_engineering(310, 2)
    drive.write_engineering(311, 3)
    settings = SerialSettings.from_drive(drive, "COM3")
    assert (settings.unit_id, settings.baudrate, settings.parity, settings.stopbits) == (9, 38400, "N", 2)
