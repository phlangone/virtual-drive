"""Sessão da aplicação: ciclo de vida do modelo e transporte, independente do Qt."""
import asyncio
from dataclasses import dataclass
from time import monotonic

from .core.parameters import Source, Access
from .devices.cfw500.drive import DriveModel
from .devices.cfw500.presets import Preset
from .protocols.rtu import RtuAdapter, available_ports
from .protocols.tcp import TcpAdapter, TcpSettings


@dataclass(frozen=True, slots=True)
class TcpEndpoint:
    host: str
    port: int
    unit_id: int
    paused: bool


@dataclass(frozen=True, slots=True)
class Snapshot:
    time: float
    registers: tuple
    motor: object
    frequency: float
    reference: float
    running: bool
    enabled: bool
    remote: bool
    stopped: bool
    hmi: tuple
    di: tuple
    do: tuple
    ai: tuple
    ao: tuple
    load: float
    supply: float
    fault: int
    alarm: int
    last_fault: int
    injection: tuple
    transport: str
    endpoint: str
    paused: bool
    clients: int
    restart_required: bool
    traces: tuple
    preset: str
    tcp_endpoint: TcpEndpoint | None = None


class Session:
    """Chamado exclusivamente em um loop proprietário asyncio, nunca por widget da GUI."""
    def __init__(self):
        self.preset = Preset.FACTORY
        self.drive = DriveModel(self.preset)
        self.drive.set_transport(None)
        self.adapter = None
        self._last_tick = monotonic()
        self._traces = ()
        self._injection = (0, 0)

    def _hmi_permissions(self):
        d = self.drive
        get = lambda a: int(d.store.read_engineering(a))
        return (get(227 if d.remote else 224) == 0,
                get(222 if d.remote else 221) == 0,
                get(226 if d.remote else 223) in (2, 3),
                get(220) in (2, 3),
                get(228 if d.remote else 225) == 1)

    def tick_idle(self):
        now = monotonic()
        dt = max(now - self._last_tick, 0)
        self._last_tick = now
        if self.adapter is None:
            while dt > 0.02:
                self.drive.tick(0.02)
                dt -= 0.02
            self.drive.tick(dt)
        run, _, _, _, jog = self._hmi_permissions()
        if not run:
            self.drive.hmi_run = False
        if not jog:
            self.drive.hmi_jog = False

    def tcp_endpoint(self):
        adapter = self.adapter
        if not isinstance(adapter, TcpAdapter):
            return None
        settings = adapter.settings
        return TcpEndpoint(settings.host, adapter.bound_port, settings.unit_id, adapter.context.paused)

    def snapshot(self):
        d, a = self.drive, self.adapter
        endpoint = ""
        if isinstance(a, RtuAdapter):
            s = a.settings
            endpoint = f"{s.port} · {s.baudrate} 8{s.parity}{s.stopbits} · ID {s.unit_id}"
        elif isinstance(a, TcpAdapter):
            endpoint = f"{a.settings.host}:{a.bound_port} · ID {a.settings.unit_id}"
        return Snapshot(
            d.time, tuple((addr, str(d.store.read_engineering(addr)), d.store.read_raw(addr)[0])
                          for addr in sorted(d.store.definitions)),
            d.motor, d.frequency, d.reference, d.running, d.enabled, d.remote, d.stopped,
            self._hmi_permissions() + (d.hmi_forward, d.hmi_enable, d.hmi_run),
            d.io.di, d.io.do, (d.io._ai_value, d.io._ai_unit, d.io.ai_percent),
            (d.io.ao_value, d.io.ao_unit, d.io.ao_percent), d.load, d.supply_voltage,
            d.fault, d.alarm, d.last_fault, self._injection,
            a.source.value if a else "", endpoint,
            bool(a and a.context.paused), a.client_count if isinstance(a, TcpAdapter) else 0,
            bool(a and a.restart_required), tuple(a.traces) if a else self._traces,
            self.preset.value, self.tcp_endpoint())

    async def stop(self):
        if self.adapter:
            a = self.adapter
            self._traces = tuple(a.traces)
            try:
                await a.stop()
            finally:
                self.adapter = None
                self._last_tick = monotonic()

    async def dispatch(self, command, *args):
        d = self.drive
        if command == "start":
            if self.adapter:
                raise RuntimeError("Stop the active server first")
            mode, settings = args
            if mode == "rtu":
                port, address, baud_index, format_index = settings
                for addr, value in ((308, address), (310, baud_index), (311, format_index)):
                    if int(d.store.read_engineering(addr)) != value:
                        d.write_engineering(addr, value)
                a = RtuAdapter(d, port)
            elif mode == "tcp":
                a = TcpAdapter(d, TcpSettings(*settings))
            else:
                raise ValueError("Unknown transport")
            await a.start()
            self.adapter = a
            self._traces = ()
        elif command == "stop":
            await self.stop()
        elif command == "pause":
            if not self.adapter:
                raise RuntimeError("No active server")
            self.adapter.pause(args[0])
        elif command == "disconnect":
            if not isinstance(self.adapter, TcpAdapter):
                raise RuntimeError("TCP server required")
            self.adapter.disconnect_clients()
        elif command == "preset":
            if self.adapter or not d.stopped:
                raise RuntimeError("Stop the server and motor before applying a preset")
            self.preset = Preset(args[0])
            self.drive = DriveModel(self.preset)
            self.drive.set_transport(None)
            self._injection = (0, 0)
            self._traces = ()
        elif command == "parameter":
            d.write_engineering(*args)
        elif command == "hmi":
            name, value = args
            permissions = dict(zip(("run", "reference", "forward", "remote", "jog"), self._hmi_permissions()))
            allowed = permissions.get("run" if name == "enable" else name, False)
            if not allowed:
                raise ValueError("HMI is not the configured command source")
            if name == "reference":
                d.write_engineering(121, value)
            else:
                d.set_hmi(**{name: value})
        elif command == "reset":
            d.reset_fault()
        elif command == "di":
            d.io.set_di(*args)
        elif command == "ai":
            d.io.set_ai(*args)
        elif command == "load":
            d.set_load(*args)
        elif command == "supply":
            d.set_supply_voltage(*args)
        elif command == "fault":
            d.inject_fault(args[0])
            self._injection = (args[0], self._injection[1])
        elif command == "alarm":
            d.inject_alarm(args[0])
            self._injection = (self._injection[0], args[0])
        elif command == "clear_injection":
            d.clear_injection()
            self._injection = (0, 0)
        elif command == "clear_trace":
            self._traces = ()
            if self.adapter:
                self.adapter.traces.clear()
        else:
            raise ValueError("Unknown application command")
        self.drive.tick(0)
        return self.snapshot()
