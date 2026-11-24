"""Real Modbus TCP wire tests on Windows/Linux via loopback sockets."""
import asyncio
import struct
from contextlib import suppress

import pytest

from virtualdrive.core.parameters import Source
from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset
from virtualdrive.protocols.rtu import RtuAdapter
from virtualdrive.protocols.tcp import TcpAdapter, TcpSettings


def adu(transaction, unit, pdu):
    return struct.pack(">HHHB", transaction, 0, len(pdu) + 1, unit) + pdu


async def exchange(reader, writer, text, transaction=1, unit=1):
    pdu = bytes.fromhex(text)
    writer.write(adu(transaction, unit, pdu))
    await writer.drain()
    header = await asyncio.wait_for(reader.readexactly(7), 2)
    tid, protocol, length, received_unit = struct.unpack(">HHHB", header)
    assert (tid, protocol, received_unit) == (transaction, 0, unit)
    return await asyncio.wait_for(reader.readexactly(length - 1), 2)


async def close(writer):
    writer.close()
    with suppress(ConnectionError, OSError):
        await writer.wait_closed()


def test_tcp_registers_and_identity():
    async def scenario():
        drive = DriveModel(Preset.TCP_READY)
        server = TcpAdapter(drive, TcpSettings(port=0))
        await server.start()
        writer = None
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", server.bound_port)
            assert await exchange(reader, writer, "03 00 64 00 02", 10) == bytes.fromhex("03 04 00 64 00 64")
            assert await exchange(reader, writer, "06 00 64 00 32", 11) == bytes.fromhex("06 00 64 00 32")
            assert await exchange(reader, writer, "10 02 AC 00 02 04 00 17 10 00", 12) == bytes.fromhex("10 02 AC 00 02")
            assert await exchange(reader, writer, "03 02 AC 00 02", 13) == bytes.fromhex("03 04 00 17 10 00")
            assert await exchange(reader, writer, "06 02 AA 00 17", 14) == bytes.fromhex("86 03")
            assert await exchange(reader, writer, "03 03 27 00 01", 15) == bytes.fromhex("83 02")
            assert await exchange(reader, writer, "04 00 05 00 01", 16) == bytes.fromhex("84 01")
            identity = await exchange(reader, writer, "2B 0E 01 00", 17)
            assert identity[:3] == bytes.fromhex("2B 0E 01")
            assert b"VirtualDrive" in identity
            await asyncio.sleep(0.15)
            assert drive.frequency > 0
            assert drive.store.read_raw(801) == [4]
            assert drive.store.read_raw(682, 2) == [0, 0]
        finally:
            if writer:
                await close(writer)
            await server.stop()
        assert drive.transport is None and server.client_count == 0
    asyncio.run(scenario())


def test_tcp_client_limit_and_shared_state():
    async def scenario():
        drive = DriveModel(Preset.TCP_READY)
        server = TcpAdapter(drive, TcpSettings(port=0))
        await server.start()
        clients = []
        try:
            for _ in range(4):
                clients.append(await asyncio.open_connection("127.0.0.1", server.bound_port))
                assert await exchange(*clients[-1], "03 00 64 00 01") == bytes.fromhex("03 02 00 64")
            assert server.client_count == 4
            assert await exchange(*clients[0], "06 00 64 00 32") == bytes.fromhex("06 00 64 00 32")
            assert await exchange(*clients[3], "03 00 64 00 01") == bytes.fromhex("03 02 00 32")
            reader, writer = await asyncio.open_connection("127.0.0.1", server.bound_port)
            try:
                try:
                    assert await asyncio.wait_for(reader.read(1), 2) == b""
                except ConnectionResetError:
                    pass
            finally:
                await close(writer)
            assert server.client_count == 4
            _, writer = clients.pop()
            await close(writer)
            for _ in range(100):
                if server.client_count == 3:
                    break
                await asyncio.sleep(0.02)
            assert server.client_count == 3
            clients.append(await asyncio.open_connection("127.0.0.1", server.bound_port))
            assert await exchange(*clients[-1], "03 00 64 00 01") == bytes.fromhex("03 02 00 32")
            assert server.client_count == 4
            server.disconnect_clients()
            assert server.client_count == 0
        finally:
            for _, writer in clients:
                await close(writer)
            await server.stop()
    asyncio.run(scenario())


def test_tcp_pause_watchdog_and_transport_exclusivity():
    async def scenario():
        drive = DriveModel(Preset.TCP_READY)
        drive.write_engineering(806, 0.2)
        server = TcpAdapter(drive, TcpSettings(port=0, unit_id=255))
        await server.start()
        writer = None
        try:
            with pytest.raises(RuntimeError):
                await RtuAdapter(drive, "unused").start()
            with pytest.raises(RuntimeError):
                await TcpAdapter(drive, TcpSettings(port=0)).start()
            reader, writer = await asyncio.open_connection("127.0.0.1", server.bound_port)
            assert await exchange(reader, writer, "10 02 AC 00 02 04 00 17 10 00", unit=255) == bytes.fromhex("10 02 AC 00 02")
            server.pause()
            writer.write(adu(2, 255, bytes.fromhex("06 00 64 00 32")))
            await writer.drain()
            with pytest.raises(asyncio.TimeoutError):
                await asyncio.wait_for(reader.read(1), 0.45)
            assert drive.alarm == 149
            assert drive.store.read_raw(100) == [100]
            server.pause(False)
            writer.write(adu(3, 1, bytes.fromhex("03 00 64 00 01")))
            await writer.drain()
            with pytest.raises(asyncio.TimeoutError):
                await asyncio.wait_for(reader.read(1), 0.15)
            assert drive.alarm == 149
            assert await exchange(reader, writer, "03 00 64 00 01", 4, unit=255) == bytes.fromhex("03 02 00 64")
            assert drive.alarm == 0
        finally:
            if writer:
                await close(writer)
            await server.stop()
        assert drive.transport is None
        await server.start()
        await server.stop()
    asyncio.run(scenario())


def test_tcp_settings_validation():
    assert TcpSettings() == TcpSettings("127.0.0.1", 502, 1)
    for args in [("invalid", 502, 1), ("127.0.0.1", -1, 1), ("127.0.0.1", 502, 256)]:
        with pytest.raises(ValueError):
            TcpSettings(*args)
