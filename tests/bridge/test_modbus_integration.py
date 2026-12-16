"""Integração HTTP com telegramas TCP reais no adaptador do VirtualDrive."""

import asyncio
import socket
from contextlib import asynccontextmanager

import pytest

pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")

from virtualdrive.bridge.api import create_app
from virtualdrive.bridge.modbus_client import ModbusBridgeClient
from virtualdrive.bridge.session import SessionManager
from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset
from virtualdrive.protocols import tcp


HEALTH = "/api/v1/health"
READ = "/api/v1/modbus/read"
WRITE = "/api/v1/modbus/write"
WRITE_MULTIPLE = "/api/v1/modbus/write-multiple"


@asynccontextmanager
async def simulator():
    drive = DriveModel(Preset.TCP_READY)
    adapter = tcp.TcpAdapter(drive, tcp.TcpSettings(port=0))
    await adapter.start()
    try:
        yield drive, adapter
    finally:
        await adapter.stop()


@asynccontextmanager
async def session(port, *, manager=None, io_timeout=0.6, admission_timeout=0.25):
    client = ModbusBridgeClient(port, io_timeout=io_timeout, admission_timeout=admission_timeout)
    manager = manager if manager is not None else SessionManager()
    headers = {"Authorization": f"Bearer {manager.take_token()}"}
    app = create_app(session=manager, backend=client)
    transport = httpx.ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1", headers=headers,
        ) as http:
            yield http


def requests(adapter):
    # O adaptador captura o ADU TCP completo; o PDU começa no byte 7.
    return [event.data[7:] for event in adapter.traces if not event.sending]


async def read(http, address, count=1):
    response = await http.post(READ, json={"address": address, "count": count})
    assert response.status_code == 200, response.text
    return response.json()["values"]


async def assert_closed(adapter):
    async with asyncio.timeout(1):
        while adapter.client_count:
            await asyncio.sleep(0.01)


def test_lab05_cycle_on_real_adapter():
    async def scenario():
        async with simulator() as (drive, adapter):
            async with session(adapter.bound_port) as http:
                assert (await http.get(HEALTH)).json()["modbus"] == "unknown"
                assert not requests(adapter)
                assert await read(http, 100) == [100]
                assert requests(adapter) == [bytes.fromhex("2b 0e 01 00"), bytes.fromhex("03 00 64 00 01")]

                ramp = await http.post(WRITE, json={"address": 100, "value": 50})
                assert ramp.json() == {"ok": True, "address": 100, "count": 1}
                assert await read(http, 100) == [50]
                assert (await http.post(WRITE, json={"address": 101, "value": 50})).status_code == 200

                for word, normalized in ((23, 4096), (19, 65536 - 4096)):
                    before = len(requests(adapter))
                    command = await http.post(WRITE_MULTIPLE, json={"address": 684, "values": [word, 4096]})
                    assert command.json() == {"ok": True, "address": 684, "count": 2}
                    assert requests(adapter)[before:] == [
                        bytes.fromhex(f"10 02 ac 00 02 04 00 {word:02x} 10 00")
                    ]
                    # Avançar a rampa com o relógio do modelo, sem atraso de parede.
                    drive.tick(4.9)
                    status, feedback = await read(http, 680, 2)
                    assert status & (1 << 8)
                    assert feedback == normalized
                    assert await read(http, 5) == [300]

                stop = await http.post(WRITE, json={"address": 684, "value": 18})
                assert stop.json() == {"ok": True, "address": 684, "count": 1}
                drive.tick(4.9)
                assert await read(http, 681) == [0]
                assert await read(http, 5) == [0]

                before = len(requests(adapter))
                forbidden = await http.post(WRITE_MULTIPLE, json={"address": 685, "values": [1, 1]})
                denied = await http.post(WRITE, json={"address": 100, "value": 50}, headers={"Authorization": ""})
                assert (forbidden.status_code, denied.status_code) == (403, 401)
                assert len(requests(adapter)) == before

                unmapped = await http.post(READ, json={"address": 807, "count": 1})
                assert unmapped.status_code == 422
                assert unmapped.json()["error"]["modbus_exception"] == 2
                assert (await http.get(HEALTH)).json()["modbus"] == "connected"
                assert await read(http, 100) == [50]
                assert adapter.client_count == 1
                assert sum(pdu[0] == 43 for pdu in requests(adapter)) == 1
            await assert_closed(adapter)

    asyncio.run(scenario())


def test_pause_timeout_watchdog_and_reconnection_without_replay():
    async def scenario():
        async with simulator() as (drive, adapter):
            drive.write_engineering(806, 0.2)
            drive.write_engineering(313, 1)
            async with session(adapter.bound_port, io_timeout=0.35, admission_timeout=0.04) as http:
                start = await http.post(WRITE_MULTIPLE, json={"address": 684, "values": [23, 4096]})
                assert start.status_code == 200
                before = len(requests(adapter))
                drive.tick(0.12)
                assert (await http.get(HEALTH)).json()["modbus"] == "connected"
                drive.tick(0.12)
                assert drive.alarm == 149
                assert len(requests(adapter)) == before

                adapter.pause()
                pending = asyncio.create_task(http.post(WRITE, json={"address": 684, "value": 23}))
                try:
                    async with asyncio.timeout(1):
                        while len(requests(adapter)) == before:
                            await asyncio.sleep(0.005)
                    busy = await http.post(READ, json={"address": 100, "count": 1})
                    assert busy.status_code == 429
                    assert busy.json()["error"]["code"] == "busy"
                    timed_out = await asyncio.wait_for(pending, timeout=1)
                finally:
                    pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
                assert timed_out.status_code == 504
                assert timed_out.json()["error"] == {
                    "code": "modbus_timeout",
                    "message": "Destino Modbus sem resposta no prazo.",
                    "write_outcome": "unknown",
                }
                assert requests(adapter)[before:] == [bytes.fromhex("06 02 ac 00 17")]
                assert not drive.store.read_raw(684)[0] & 1
                assert (await http.get(HEALTH)).json()["modbus"] == "disconnected"

                adapter.pause(False)
                before = len(requests(adapter))
                assert await read(http, 100) == [100]
                assert requests(adapter)[before:] == [
                    bytes.fromhex("2b 0e 01 00"), bytes.fromhex("03 00 64 00 01")
                ]
                assert drive.alarm == 0
                assert not drive.store.read_raw(684)[0] & 1
                drive.tick(0.1)
                assert drive.frequency == 0

    asyncio.run(scenario())


def test_unavailable_and_wrong_identity_do_not_send_writes(monkeypatch):
    async def scenario():
        body = {"address": 100, "value": 50}
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            async with session(reserved.getsockname()[1]) as http:
                response = await http.post(WRITE, json=body)
                assert response.status_code == 503
                assert set(response.json()["error"]) == {"code", "message"}
                assert (await http.get(HEALTH)).json()["modbus"] == "disconnected"

        async with simulator() as (drive, adapter):
            async with session(adapter.bound_port) as http:
                response = await http.post(WRITE, json=body)
                assert response.status_code == 502
                assert set(response.json()["error"]) == {"code", "message"}
                assert requests(adapter) == [bytes.fromhex("2b 0e 01 00")]
                assert drive.store.read_raw(100) == [100]
                assert (await http.get(HEALTH)).json()["modbus"] == "disconnected"

    original = tcp.device_identity

    def wrong_identity():
        identity = original()
        identity.ProductCode = "OUTRO"
        return identity

    monkeypatch.setattr(tcp, "device_identity", wrong_identity)
    asyncio.run(scenario())


def test_cancelled_write_closes_connection():
    async def scenario():
        async with simulator() as (_drive, adapter):
            async with session(adapter.bound_port) as http:
                assert await read(http, 100) == [100]
                adapter.pause()
                before = len(requests(adapter))
                pending = asyncio.create_task(http.post(WRITE, json={"address": 100, "value": 50}))
                try:
                    async with asyncio.timeout(1):
                        while len(requests(adapter)) == before:
                            await asyncio.sleep(0.005)
                finally:
                    pending.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await pending
                await assert_closed(adapter)
                assert (await http.get(HEALTH)).json()["modbus"] == "disconnected"
                assert requests(adapter)[before:] == [bytes.fromhex("06 00 64 00 32")]
                adapter.pause(False)
                assert await read(http, 100) == [100]

    asyncio.run(scenario())


def test_unexpected_write_echo_is_not_an_acknowledgement(monkeypatch):
    async def scenario():
        async with simulator() as (drive, adapter):
            async with session(adapter.bound_port) as http:
                response = await http.post(WRITE, json={"address": 100, "value": 50})
                assert response.status_code == 502
                assert response.json()["error"]["write_outcome"] == "unknown"
                assert "modbus_exception" not in response.json()["error"]
                assert requests(adapter) == [bytes.fromhex("2b 0e 01 00"), bytes.fromhex("06 00 64 00 32")]
                assert drive.store.read_raw(100) == [50]
                await assert_closed(adapter)

    original = tcp.restrict_functions

    def wrong_echo(sending, pdu):
        if sending and pdu.function_code == 6:
            pdu.address = 101
        return original(sending, pdu)

    monkeypatch.setattr(tcp, "restrict_functions", wrong_echo)
    asyncio.run(scenario())


def test_identity_deadline_expires_before_any_write():
    async def scenario():
        async with simulator() as (drive, adapter):
            adapter.pause()
            async with session(adapter.bound_port, io_timeout=0.35) as http:
                # Limite externo para detectar espera além do orçamento de conexão e FC43.
                async with asyncio.timeout(0.85):
                    response = await http.post(WRITE, json={"address": 100, "value": 50})
                assert response.status_code == 504
                assert "write_outcome" not in response.json()["error"]
                assert requests(adapter) == [bytes.fromhex("2b 0e 01 00")]
                assert drive.store.read_raw(100) == [100]
                await assert_closed(adapter)

    asyncio.run(scenario())


@pytest.mark.parametrize("phase", ["connect", "identify"])
def test_expiration_during_connection_or_identity_prevents_write(monkeypatch, phase):
    from pymodbus.client import AsyncModbusTcpClient
    from virtualdrive.bridge.session import SessionState

    async def scenario():
        reached = asyncio.Event()
        release = asyncio.Event()
        now = [0]
        manager = SessionManager(10, clock=lambda: now[0])
        name = "connect" if phase == "connect" else "read_device_information"
        original = getattr(AsyncModbusTcpClient, name)

        async def gated(self, *args, **kwargs):
            result = await original(self, *args, **kwargs)
            reached.set()
            await release.wait()
            return result

        monkeypatch.setattr(AsyncModbusTcpClient, name, gated)
        async with simulator() as (drive, adapter):
            async with session(adapter.bound_port, manager=manager) as http:
                pending = asyncio.create_task(http.post(WRITE, json={"address": 100, "value": 50}))
                try:
                    await asyncio.wait_for(reached.wait(), 1)
                    now[0] = 10
                    assert manager.state is SessionState.EXPIRED
                    release.set()
                    response = await asyncio.wait_for(pending, 1)
                    assert response.status_code == 401
                    assert "write_outcome" not in response.json()["error"]
                    assert [pdu[0] for pdu in requests(adapter)] == ([] if phase == "connect" else [43])
                    assert drive.store.read_raw(100) == [100]
                    await assert_closed(adapter)
                finally:
                    release.set()
                    await asyncio.gather(pending, return_exceptions=True)

    asyncio.run(scenario())


@pytest.mark.parametrize("reason", ["expired", "revoked"])
def test_invalidated_session_drains_wire_write_and_rejects_waiter(monkeypatch, reason):
    async def scenario():
        queued = asyncio.Event()
        now = [0]
        manager = SessionManager(10, clock=lambda: now[0])
        original = ModbusBridgeClient.execute

        async def spy(self, operation, *, admit):
            if operation.address == 101:
                queued.set()
            return await original(self, operation, admit=admit)

        monkeypatch.setattr(ModbusBridgeClient, "execute", spy)
        async with simulator() as (_drive, adapter):
            async with session(adapter.bound_port, manager=manager, io_timeout=0.35, admission_timeout=0.6) as http:
                assert await read(http, 100) == [100]
                before = len(requests(adapter))
                adapter.pause()
                active = asyncio.create_task(http.post(WRITE, json={"address": 100, "value": 50}))
                pending = None
                try:
                    async with asyncio.timeout(1):
                        while len(requests(adapter)) == before:
                            await asyncio.sleep(0.005)
                    pending = asyncio.create_task(http.post(WRITE, json={"address": 101, "value": 40}))
                    await asyncio.wait_for(queued.wait(), 1)
                    if reason == "expired":
                        now[0] = 10
                    else:
                        manager.revoke()

                    assert (await http.get(HEALTH)).status_code == 401
                    sent, unsent = await asyncio.wait_for(asyncio.gather(active, pending), 1)
                    assert sent.status_code == 504
                    assert sent.json()["error"]["write_outcome"] == "unknown"
                    assert unsent.status_code == 401
                    assert "write_outcome" not in unsent.json()["error"]
                    await assert_closed(adapter)
                    assert requests(adapter)[before:] == [bytes.fromhex("06 00 64 00 32")]
                finally:
                    active.cancel()
                    if pending:
                        pending.cancel()
                    await asyncio.gather(*(task for task in (active, pending) if task), return_exceptions=True)

    asyncio.run(scenario())


def test_idle_expiry_closes_real_socket_and_watchdog_stops_motor():
    from time import monotonic

    async def scenario():
        offset = [0.0]
        manager = SessionManager(10, clock=lambda: monotonic() + offset[0])
        offset[0] = 8.5
        async with simulator() as (drive, adapter):
            drive.write_engineering(806, 5)
            drive.write_engineering(313, 1)
            async with session(adapter.bound_port, manager=manager) as http:
                assert (await http.post(WRITE_MULTIPLE, json={"address": 684, "values": [23, 4096]})).status_code == 200
                drive.tick(2)
                assert drive.frequency > 0
                before = len(requests(adapter))
                # Nenhum HTTP adicional deve ser necessário para fechar a conexão.
                async with asyncio.timeout(3):
                    while adapter.client_count:
                        await asyncio.sleep(0.02)
                assert (await http.get(HEALTH)).status_code == 401
                drive.tick(5.1)
                assert drive.frequency == 0 and drive.alarm == 149
                assert len(requests(adapter)) == before

    asyncio.run(scenario())


def test_confirmed_in_flight_write_keeps_ack_after_revocation(monkeypatch):
    async def scenario():
        seen = asyncio.Event()
        release = asyncio.Event()
        manager = SessionManager()
        original = ModbusBridgeClient._exchange

        async def gate(self, operation, *, writing=False):
            response = await original(self, operation, writing=writing)
            if writing:
                seen.set()
                await release.wait()
            return response

        monkeypatch.setattr(ModbusBridgeClient, "_exchange", gate)
        async with simulator() as (drive, adapter):
            async with session(adapter.bound_port, manager=manager) as http:
                pending = asyncio.create_task(http.post(WRITE, json={"address": 100, "value": 50}))
                try:
                    await asyncio.wait_for(seen.wait(), 1)
                    manager.revoke()
                    assert drive.store.read_raw(100) == [50]
                    assert adapter.client_count == 1
                    assert (await http.get(HEALTH)).status_code == 401
                    release.set()
                    result = await asyncio.wait_for(pending, 1)
                    assert result.json() == {"ok": True, "address": 100, "count": 1}
                    assert [pdu[0] for pdu in requests(adapter)] == [43, 6]
                    await assert_closed(adapter)
                finally:
                    release.set()
                    await asyncio.gather(pending, return_exceptions=True)

    asyncio.run(scenario())


def test_last_admission_gate_runs_at_pdu_send(monkeypatch):
    from pymodbus.client import AsyncModbusTcpClient

    async def scenario():
        seen = asyncio.Event()
        release = asyncio.Event()
        manager = SessionManager()
        original = AsyncModbusTcpClient.write_register

        async def gate(self, *args, **kwargs):
            seen.set()
            await release.wait()
            return await original(self, *args, **kwargs)

        monkeypatch.setattr(AsyncModbusTcpClient, "write_register", gate)
        async with simulator() as (drive, adapter):
            async with session(adapter.bound_port, manager=manager) as http:
                pending = asyncio.create_task(http.post(WRITE, json={"address": 100, "value": 50}))
                try:
                    await asyncio.wait_for(seen.wait(), 1)
                    manager.revoke()
                    release.set()
                    result = await asyncio.wait_for(pending, 1)
                    assert result.status_code == 401
                    assert "write_outcome" not in result.json()["error"]
                    assert [pdu[0] for pdu in requests(adapter)] == [43]
                    assert drive.store.read_raw(100) == [100]
                    await assert_closed(adapter)
                finally:
                    release.set()
                    await asyncio.gather(pending, return_exceptions=True)

    asyncio.run(scenario())


def test_frequency_limits_write_scope():
    async def scenario():
        async with simulator() as (drive, adapter):
            async with session(adapter.bound_port) as http:
                for address, value in ((133, 50), (134, 600)):
                    reply = await http.post(WRITE, json={"address": address, "value": value})
                    assert reply.json() == {"ok": True, "address": address, "count": 1}
                reply = await http.post(WRITE_MULTIPLE, json={"address": 133, "values": [60, 550]})
                assert reply.json() == {"ok": True, "address": 133, "count": 2}
                assert await read(http, 133, 2) == [60, 550]
                assert drive.store.read_raw(133, 2) == [60, 550]

                invalid = await http.post(WRITE, json={"address": 134, "value": 5001})
                assert invalid.status_code == 422
                assert await read(http, 133, 2) == [60, 550]

                before = len(requests(adapter))
                for address in (132, 135):
                    assert (await http.post(WRITE, json={"address": address, "value": 1})).status_code == 403
                assert (await http.post(WRITE_MULTIPLE, json={
                    "address": 133, "values": [60, 550, 1],
                })).status_code == 403
                assert len(requests(adapter)) == before

    asyncio.run(scenario())
