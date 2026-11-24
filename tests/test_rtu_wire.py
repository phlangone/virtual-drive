"""RTU frames over a Linux pseudo-terminal, without external hardware."""
import asyncio
import os
import sys

import pytest
from pymodbus.framer import FramerRTU

from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset
from virtualdrive.protocols.rtu import RtuAdapter

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Requires Linux PTY")


def frame(hex_data):
    data = bytes.fromhex(hex_data)
    return data + FramerRTU.compute_CRC(data).to_bytes(2, "big")


async def exchange(fd, data, size, timeout=2.0):
    os.write(fd, data)
    received = bytearray()
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while loop.time() < end:
        try:
            received.extend(os.read(fd, 4096))
        except BlockingIOError:
            pass
        if size and len(received) >= size:
            break
        await asyncio.sleep(0.01)
    return bytes(received)


def test_serial_wire_roundtrip():
    import pty

    async def scenario():
        master, slave = pty.openpty()
        os.set_blocking(master, False)
        drive = DriveModel(Preset.RTU_READY)
        # Pseudo-terminals do not emulate electrical parity or RS485.
        drive.write_engineering(311, 0)
        adapter = RtuAdapter(drive, os.ttyname(slave))
        try:
            await adapter.start()
            await asyncio.sleep(0.1)
            assert await exchange(master, frame("01 03 00 64 00 02"), 9) == frame("01 03 04 00 64 00 64")
            assert await exchange(master, frame("01 06 00 64 00 32"), 8) == frame("01 06 00 64 00 32")
            assert await exchange(master, frame("01 10 02 AA 00 02 04 00 17 10 00"), 8) == frame("01 10 02 AA 00 02")
            assert await exchange(master, frame("01 03 02 AA 00 02"), 9) == frame("01 03 04 00 17 10 00")
            assert await exchange(master, frame("01 06 02 A8 00 01"), 5) == frame("01 86 03")
            assert await exchange(master, frame("01 03 03 27 00 01"), 5) == frame("01 83 02")
            assert await exchange(master, frame("01 04 00 05 00 01"), 5) == frame("01 84 01")
            assert not await exchange(master, frame("02 03 00 64 00 01"), 0, 0.2)
            adapter.pause()
            assert not await exchange(master, frame("01 06 00 64 00 64"), 0, 0.2)
            assert drive.store.read_raw(100) == [50]
            adapter.pause(False)
            assert await exchange(master, frame("01 03 00 64 00 01"), 7) == frame("01 03 02 00 32")
            assert drive.frequency > 0
        finally:
            await adapter.stop()
            os.close(master)
            os.close(slave)
    asyncio.run(scenario())
