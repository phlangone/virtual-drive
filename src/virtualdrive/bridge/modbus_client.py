"""Sessão Modbus TCP persistente com verificação de identidade."""

import asyncio
from struct import error as StructError

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ConnectionException, ModbusIOException
from pymodbus.pdu import ExceptionResponse
from pymodbus.pdu.mei_message import ReadDeviceInformationResponse
from pymodbus.pdu.register_message import (
    ReadHoldingRegistersResponse,
    WriteMultipleRegistersResponse,
    WriteSingleRegisterResponse,
)

from .errors import BridgeError
from .schemas import ReadRequest, WriteRequest
from .security import LOOPBACK


UNIT_ID = 1
ADMISSION_TIMEOUT = 0.25
IO_TIMEOUT = 2.0


class ModbusBridgeClient:
    """Serializar conexão, identificação e transação em um único loop."""

    def __init__(self, port=1502, *, io_timeout=IO_TIMEOUT, admission_timeout=ADMISSION_TIMEOUT):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("A porta Modbus deve estar entre 1 e 65535.")
        self.port = port
        self.io_timeout = io_timeout
        self.admission_timeout = admission_timeout
        self.client = None
        self.lock = asyncio.Lock()
        self.state = "unknown"

    def close(self):
        if self.client is not None:
            self.client.close()
            self.client = None
        if self.state != "unknown":
            self.state = "disconnected"

    async def drain(self):
        """Fechar após a troca em curso, sem iniciar outra transação."""
        async with self.lock:
            self.close()

    def _on_connection(self, connected):
        if not connected:
            self.state = "disconnected"

    async def _connect(self, admit):
        admit()
        if self.client is not None and self.client.connected and self.state == "connected":
            return
        self.close()
        self.state = "disconnected"

        def guard_pdu(sending, pdu):
            if sending:
                # Última barreira no PyModbus, imediatamente antes de montar e enviar o ADU.
                admit()
            return pdu

        self.client = AsyncModbusTcpClient(
            LOOPBACK, port=self.port, retries=0, reconnect_delay=0,
            # O prazo externo distingue a expiração de um erro do decodificador.
            timeout=self.io_timeout + 0.25, trace_connect=self._on_connection, trace_pdu=guard_pdu,
        )
        try:
            async with asyncio.timeout(self.io_timeout):
                connected = await self.client.connect()
        except (TimeoutError, ConnectionException, OSError):
            raise BridgeError("modbus_unavailable") from None
        admit()
        if not connected:
            raise BridgeError("modbus_unavailable")

        identity = await self._exchange(
            self.client.read_device_information(read_code=1, object_id=0, device_id=UNIT_ID)
        )
        if (
            not isinstance(identity, ReadDeviceInformationResponse)
            or identity.dev_id != UNIT_ID
            or identity.read_code != 1
            or identity.information.get(0) != b"VirtualDrive"
            or identity.information.get(1) != b"CFW500-EMU"
        ):
            raise BridgeError("invalid_modbus_response")
        self.state = "connected"

    async def _exchange(self, operation, *, writing=False):
        try:
            async with asyncio.timeout(self.io_timeout):
                try:
                    return await operation
                except ModbusIOException as exc:
                    # PyModbus 3.11.4 converte o cancelamento do await em ModbusIOException.
                    if isinstance(exc.__cause__, asyncio.CancelledError):
                        raise exc.__cause__ from None
                    raise
        except BridgeError:
            raise
        except TimeoutError:
            raise BridgeError("modbus_timeout", write_unknown=writing) from None
        except (ConnectionException, OSError):
            raise BridgeError("modbus_unavailable", write_unknown=writing) from None
        except (ModbusIOException, StructError):
            raise BridgeError("invalid_modbus_response", write_unknown=writing) from None
        except Exception:
            raise BridgeError("internal_error", write_unknown=writing) from None

    async def execute(self, request, *, admit):
        admit()
        try:
            async with asyncio.timeout(self.admission_timeout):
                await self.lock.acquire()
        except TimeoutError:
            admit()
            raise BridgeError("busy") from None

        try:
            await self._connect(admit)
            admit()
            return await self._execute_registers(request)
        except BridgeError as exc:
            if exc.code != "modbus_exception":
                self.close()
            raise
        except BaseException:
            # Uma conexão interrompida pode conter uma resposta atrasada.
            self.close()
            raise
        finally:
            self.lock.release()

    async def _execute_registers(self, request):
        client = self.client
        address = request.address
        reading = isinstance(request, ReadRequest)
        if reading:
            function = 3
            operation = client.read_holding_registers(address, count=request.count, device_id=UNIT_ID)
        elif isinstance(request, WriteRequest):
            function = 6
            operation = client.write_register(address, request.value, device_id=UNIT_ID)
        else:
            function = 16
            operation = client.write_registers(address, request.values, device_id=UNIT_ID)

        response = await self._exchange(operation, writing=not reading)
        if (
            isinstance(response, ExceptionResponse)
            and response.dev_id == UNIT_ID
            and response.function_code == (function | 0x80)
            and 1 <= response.exception_code <= 255
        ):
            raise BridgeError("modbus_exception", modbus_exception=response.exception_code)

        if getattr(response, "dev_id", None) == UNIT_ID:
            if (
                reading and isinstance(response, ReadHoldingRegistersResponse)
                and len(response.registers) == request.count
            ):
                return {"ok": True, "address": address, "values": response.registers}
            if (
                function == 6 and isinstance(response, WriteSingleRegisterResponse)
                and response.address == address and response.registers == [request.value]
            ) or (
                function == 16 and isinstance(response, WriteMultipleRegistersResponse)
                and response.address == address and response.count == request.length
            ):
                return {"ok": True, "address": address, "count": request.length}

        raise BridgeError("invalid_modbus_response", write_unknown=not reading)
