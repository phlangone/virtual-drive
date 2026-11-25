"""Servidor assíncrono Modbus RTU de dispositivo único usando PyModbus."""
from dataclasses import dataclass

from pymodbus.server import ModbusSerialServer
from serial.tools.list_ports import comports

from virtualdrive.core.parameters import Source
from .modbus import AddressedContext, device_identity, restrict_functions
from .runtime import AdapterRuntime, PacketTrace

BAUD_RATES = (9600, 19200, 38400)
BYTE_FORMATS = (("N", 1), ("E", 1), ("O", 1), ("N", 2), ("E", 2), ("O", 2))


@dataclass(frozen=True)
class SerialSettings:
    port: str
    unit_id: int
    baudrate: int
    parity: str
    stopbits: int

    @classmethod
    def from_drive(cls, drive, port):
        if not port:
            raise ValueError("Select a serial port")
        read = lambda address: drive.store.read_raw(address)[0]
        parity, stopbits = BYTE_FORMATS[read(311)]
        return cls(port, read(308), BAUD_RATES[read(310)], parity, stopbits)


def available_ports():
    return sorted(port.device for port in comports())


class RtuAdapter(AdapterRuntime):
    def __init__(self, drive, port, *, handle_local_echo=False):
        super().__init__(drive, Source.RTU)
        self.port = port
        self.handle_local_echo = handle_local_echo
        self.settings = None

    @property
    def restart_required(self):
        return self.settings is not None and SerialSettings.from_drive(
            self.drive, self.port) != self.settings

    async def start(self):
        self._claim()
        try:
            cfg = self.settings = SerialSettings.from_drive(self.drive, self.port)
            self.context = AddressedContext(self.drive, cfg.unit_id, Source.RTU)
            server = ModbusSerialServer(
                self.context, port=cfg.port, baudrate=cfg.baudrate,
                bytesize=8, parity=cfg.parity, stopbits=cfg.stopbits,
                ignore_missing_devices=True, broadcast_enable=False,
                identity=device_identity(), trace_packet=self._trace,
                trace_pdu=restrict_functions, handle_local_echo=self.handle_local_echo,
                reconnect_delay=0,
            )
            await self._start_server(server)
        except BaseException:
            self.context = self.settings = None
            self._release()
            raise

    async def stop(self):
        try:
            await super().stop()
        finally:
            self.settings = None
