"""Bridge PyModbus 3.11.4 to the single authoritative parameter store."""
from pymodbus.constants import ExcCodes
from pymodbus.datastore import ModbusServerContext
from pymodbus.datastore.context import ModbusBaseDeviceContext
from pymodbus.exceptions import NoSuchIdException
from pymodbus.pdu import ExceptionResponse, ModbusPDU
from pymodbus.pdu.device import ModbusDeviceIdentification

from virtualdrive import __version__
from virtualdrive.core.parameters import ParameterError, Source


class DriveContext(ModbusBaseDeviceContext):
    """Use PDU addresses directly; do not apply PyModbus's default +1 offset."""
    def __init__(self, drive, source: Source):
        self.drive = drive
        self.source = source

    def reset(self):
        # Lifecycle belongs to the application, not the datastore.
        pass

    def getValues(self, func_code, address, count=1):
        if func_code not in (3, 6):
            return ExcCodes.ILLEGAL_FUNCTION
        if not 1 <= count <= 125:
            return ExcCodes.ILLEGAL_VALUE
        try:
            return self.drive.store.read_raw(address, count)
        except ParameterError as exc:
            return ExcCodes(exc.exception_code)

    def setValues(self, func_code, address, values):
        if func_code not in (6, 16):
            return ExcCodes.ILLEGAL_FUNCTION
        if not 1 <= len(values) <= (1 if func_code == 6 else 123):
            return ExcCodes.ILLEGAL_VALUE
        try:
            self.drive.write_raw(address, values, source=self.source)
            self.drive.tick(0)
        except ParameterError as exc:
            return ExcCodes(exc.exception_code)
        return None


class AddressedContext(ModbusServerContext):
    """Filter wrong addresses and paused communication before any mutation.

    PyModbus with ignore_missing_devices=True discards NoSuchIdException.
    Context selection occurs only after its RTU framer accepts a CRC.
    """
    def __init__(self, drive, unit_id: int, source: Source):
        self.drive = drive
        self.source = source
        self.unit_id = unit_id
        self.paused = False
        super().__init__(devices={unit_id: DriveContext(drive, source)}, single=False)

    def __getitem__(self, device_id):
        if self.paused or self.drive.transport is not self.source or device_id != self.unit_id:
            raise NoSuchIdException("Device not responding")
        context = super().__getitem__(device_id)
        self.drive.notify_telegram(self.source)
        self.drive.tick(0)
        return context


class UnsupportedRequest(ModbusPDU):
    """Reject decoded services outside the educational subset."""
    def __init__(self, request):
        super().__init__(dev_id=request.dev_id, transaction_id=request.transaction_id)
        self.function_code = request.function_code

    async def update_datastore(self, context):
        return ExceptionResponse(self.function_code, ExcCodes.ILLEGAL_FUNCTION)


def restrict_functions(sending, pdu):
    if not sending and (
        pdu.function_code not in (3, 6, 16, 43)
        or (pdu.function_code == 43 and pdu.sub_function_code != 14)
    ):
        return UnsupportedRequest(pdu)
    return pdu


def device_identity():
    identity = ModbusDeviceIdentification()
    identity.VendorName = "VirtualDrive"
    identity.ProductCode = "CFW500-EMU"
    identity.MajorMinorRevision = __version__
    identity.ProductName = "Independent CFW500 educational emulator"
    return identity
