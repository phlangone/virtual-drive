"""Modelo comportamental CFW500 sem GUI. Todas as chamadas pertencem a uma única thread."""
from math import copysign, isfinite, sqrt
from collections.abc import Iterable

from virtualdrive.core.parameters import IllegalValue, Source
from .catalog import MOTOR_POWER_KW
from .io import VirtualIO
from .motor import MotorRatings, MotorTelemetry, calculate_motor, clamp
from .presets import Preset, new_store


class DriveModel:
    """Modelo determinístico; avançar segundos explicitamente, sem espera.

    Adaptadores de transporte devem usar write_raw e notify_telegram, sem alterar
    o armazenamento diretamente. Ele permanece disponível para leituras e testes.
    """
    def __init__(self, preset: Preset = Preset.FACTORY):
        self.store = new_store(preset)
        self.io = VirtualIO()
        self.transport = Source.TCP if preset is Preset.TCP_READY else Source.RTU
        self.time = 0.0
        self.frequency = 0.0
        self.reference = 0.0
        self.motor = MotorTelemetry()
        self.energy_kwh = 0.0
        self.enabled_hours = 0.0
        self.load = 0.5
        self.supply_voltage = 220.0
        self.hmi_run = False
        self.hmi_enable = True
        self.hmi_jog = False
        self.hmi_forward = True
        self.hmi_remote = False
        self._mode_selection = None
        self._direction_selection = None
        self._local_override = False
        self._last_telegram = None
        self._comm_error = False
        self._watchdog_action = None
        self._injected_fault = 0
        self._injected_alarm = 0
        self.fault = 0
        self.last_fault = 0
        self.alarm = 0
        self._restart_inhibit = False
        self._reset_previous = False
        self._hmi_reset = False
        self.running = False
        self.enabled = False
        self.remote = False
        self.tick(0)

    def _v(self, address):
        return float(self.store.read_engineering(address))

    def _i(self, address):
        return int(self.store.read_engineering(address))

    def _raw(self, address):
        return self.store.read_raw(address)[0]

    @property
    def stopped(self):
        return not self.running and self.frequency == 0

    def write_raw(self, address: int, words: Iterable[int], *, source: Source):
        if not isinstance(source, Source):
            raise IllegalValue("Invalid source")
        if source is not Source.HMI and source is not self.transport:
            raise IllegalValue("Inactive transport")
        self.store.write_raw(address, words, source=source, stopped=self.stopped)

    def write_engineering(self, address, value, *, source=Source.HMI):
        if not isinstance(source, Source):
            raise IllegalValue("Invalid source")
        if source is not Source.HMI and source is not self.transport:
            raise IllegalValue("Inactive transport")
        self.store.write_engineering(address, value, source=source, stopped=self.stopped)

    def set_load(self, fraction):
        if not isfinite(fraction) or not 0 <= fraction <= 1:
            raise ValueError("Load must be 0..1")
        self.load = float(fraction)

    def set_supply_voltage(self, volts):
        if not isfinite(volts) or not 0 <= volts <= 600:
            raise ValueError("Supply must be 0..600 V")
        self.supply_voltage = float(volts)

    def set_hmi(self, *, run=None, enable=None, forward=None, remote=None, jog=None):
        for name, value in (("run", run), ("enable", enable), ("forward", forward),
                            ("remote", remote), ("jog", jog)):
            if value is not None:
                if type(value) is not bool:
                    raise ValueError("HMI commands must be boolean")
                setattr(self, "hmi_" + name, value)
        if remote is not None:
            self._local_override = False

    def set_transport(self, source):
        if source not in (None, Source.RTU, Source.TCP) or isinstance(source, str) and not isinstance(source, Source):
            raise ValueError("Choose RTU, TCP or None")
        if source is self.transport:
            return
        for addr, src in ((682, Source.RTU), (684, Source.TCP)):
            self.store.write_raw(addr, [0, 0], source=src, stopped=True)
        self.store.write_raw(695, [0, 0, 0, 0], source=Source.RTU, stopped=True)
        self.transport = source
        self._last_telegram = None
        self._comm_error = False
        self._watchdog_action = None
        self._local_override = False
        self._network_ao_allowed = True
        self.tick(0)

    def notify_telegram(self, source):
        """Chamar apenas para telegrama válido endereçado; nunca para tráfego descartado."""
        if source is not self.transport or source is None:
            return False
        self._last_telegram = self.time
        self._comm_error = False
        self._watchdog_action = None
        return True

    def inject_fault(self, code):
        if type(code) is not int or code not in (21, 22, 51, 70, 72, 248):
            raise ValueError("Unsupported injected fault")
        self._injected_fault = code
        self._latch_fault(code)
        self.tick(0)

    def inject_alarm(self, code):
        if type(code) is not int or code not in (46, 50, 148):
            raise ValueError("Unsupported injected alarm")
        self._injected_alarm = code
        self.tick(0)

    def clear_injection(self):
        self._injected_fault = self._injected_alarm = 0
        self.tick(0)

    def reset_fault(self):
        """Solicitação de reset pela IHM; processada no próximo tick."""
        self._hmi_reset = True

    def _latch_fault(self, code):
        if self.fault == 0:
            self.fault = self.last_fault = code
        self._restart_inhibit = True

    def _word(self, source):
        if source is not self.transport:
            return 0
        return self._raw(682 if source is Source.RTU else 684)

    def _ref(self, source, fn):
        if source is not self.transport:
            return 0.0
        return self._v(683 if source is Source.RTU else 685) * fn / 8192

    def _ratings(self):
        return MotorRatings(self._v(403), self._v(400), self._v(401),
                            self._v(402), MOTOR_POWER_KW[self._i(404)]*1000,
                            self._v(399)/100)

    def _signals(self):
        return self.io.signals([self._i(a) for a in range(263, 267)])

    def _commands(self, di, ratings):
        serial, ethernet = self._word(Source.RTU), self._word(Source.TCP)
        mode = self._i(220)
        if mode != self._mode_selection:
            self._local_override = False
            if mode in (2, 3):
                self.hmi_remote = mode == 3
            self._mode_selection = mode
        remote = ({0: False, 1: True, 2: self.hmi_remote, 3: self.hmi_remote,
                   4: di.get(9, False), 5: bool(serial & 16), 6: bool(serial & 16),
                   9: bool(ethernet & 16), 10: bool(ethernet & 16)})[mode]
        self.remote = remote and not self._local_override
        ref_select = self._i(222 if self.remote else 221)
        direction_select = self._i(226 if self.remote else 223)
        run_select = self._i(227 if self.remote else 224)
        jog_select = self._i(228 if self.remote else 225)
        if direction_select != self._direction_selection:
            if direction_select in (2, 3):
                self.hmi_forward = direction_select == 2
            self._direction_selection = direction_select
        # Referência de rede positiva/negativa combina com o bit de sentido.
        # Zona morta analógica de fábrica inativa (P0230 = 0): 0% corresponde ao mínimo.
        ai = self.io.ai_percent / 100
        minimum, maximum = self._v(133), self._v(134)
        ai_ref = copysign(minimum + abs(ai)*(maximum-minimum), ai)
        ref = {0: self._v(121), 1: ai_ref if self._i(231) == 0 else 0.0,
               9: self._ref(Source.RTU, ratings.frequency),
               11: self._ref(Source.TCP, ratings.frequency)}[ref_select]
        forward = {0: True, 1: False, 2: self.hmi_forward, 3: self.hmi_forward,
                   4: di.get(8, False), 5: bool(serial & 4), 6: bool(serial & 4),
                   9: bool(ethernet & 4), 10: bool(ethernet & 4)}[direction_select]
        if run_select == 0:
            run, enable, quick = self.hmi_run, self.hmi_enable, False
        elif run_select == 1:
            run, enable, quick = di.get(1, False), di.get(2, True), False
        else:
            word = serial if run_select == 2 else ethernet
            run, enable, quick = bool(word & 1), bool(word & 2), bool(word & 64)
        jog = {0: False, 1: self.hmi_jog, 2: di.get(10, False),
               3: bool(serial & 8), 5: bool(ethernet & 8)}[jog_select]
        second = {0: False, 1: True, 2: di.get(14, False),
                  3: bool(serial & 32), 5: bool(ethernet & 32)}[self._i(105)]
        reset = self._hmi_reset or di.get(20, False) or bool((serial | ethernet) & 128)
        return ref, forward, run, enable, jog, second, quick, reset, run_select

    def _watchdog(self, commands):
        if self.transport is None:
            return
        timeout = self._v(314 if self.transport is Source.RTU else 806)
        if timeout == 0:
            self._comm_error = False
            self._watchdog_action = None
            return
        if self._last_telegram is None or self.time-self._last_telegram <= timeout+1e-9:
            return
        if self._comm_error:
            return
        self._comm_error = True
        action = self._i(313)
        self._watchdog_action = action
        addr = 682 if self.transport is Source.RTU else 684
        network_selected = commands[-1] == (2 if self.transport is Source.RTU else 4)
        if action == 5:
            self._latch_fault(228 if self.transport is Source.RTU else 249)
        if not network_selected:
            return
        word = self._raw(addr)
        if action == 1:
            word &= ~9  # parada por rampa, incluindo JOG
        elif action == 2:
            word &= ~11  # desabilitação geral, gira, JOG
        elif action in (3, 4):
            self._local_override = True
            word &= ~16
            if action == 4 and self._i(224) == 0 and self._i(221) == 0:
                ref, forward, run, enable, _, _, _, _, _ = commands
                self.hmi_run, self.hmi_enable = run, enable
                self.hmi_forward = (ref >= 0) == forward
                self._direction_selection = self._i(223)
                self.store.write_engineering(121, clamp(abs(ref), 0, 500),
                                             source=Source.HMI, stopped=True)
            else:
                self.hmi_run = self.hmi_jog = False
        self.store.write_raw(addr, [word], source=self.transport, stopped=True)

    def _ramp(self, target, dt, maximum, second):
        acc = self._v(102 if second else 100)
        dec = self._v(103 if second else 101)
        current = self.frequency
        # Consumir o tempo de desaceleração antes de acelerar no sentido oposto.
        if current * target < 0:
            time_to_zero = abs(current)*dec/maximum
            if dt < time_to_zero:
                return copysign(max(0, abs(current)-maximum/dec*dt), current)
            dt -= time_to_zero
            current = 0.0
        rate = maximum / (acc if abs(target) > abs(current) else dec)
        delta = target-current
        if abs(delta) <= rate*dt+1e-10:
            return target
        return current + copysign(rate*dt, delta)

    def tick(self, dt: float):
        if not isfinite(dt) or dt < 0:
            raise ValueError("Time step must be finite and nonnegative")
        self.time += dt
        if self._i(849) == 1 and self.transport is Source.TCP:
            self.store.write_raw(849, [0], source=Source.HMI, stopped=True)
            self._last_telegram = None
            self._comm_error = False
            self._watchdog_action = None
            self.store.write_raw(684, [0, 0], source=Source.TCP, stopped=True)
        self.io.update_ai(dt, self._i(233), self._v(232), self._v(234), self._v(235))
        ratings = self._ratings()
        di = self._signals()
        commands = self._commands(di, ratings)
        self._watchdog(commands)
        ref, forward, run, enable, jog, second, quick, reset, _ = self._commands(di, ratings)
        # Reset apenas na borda e após desaparecer a causa.
        reset_edge = reset and not self._reset_previous
        self._reset_previous = reset
        self._hmi_reset = False
        if self._injected_fault:
            self._latch_fault(self._injected_fault)
        if reset_edge and not self._injected_fault and not (
                self._comm_error and self._watchdog_action == 5):
            self.fault = 0
        if not (run or jog) and not self.fault:
            self._restart_inhibit = False
        self.alarm = self._injected_alarm or (
            (128 if self.transport is Source.RTU else 149)
            if self._comm_error and self._watchdog_action != 5 else 0)
        minimum, maximum = self._v(133), self._v(134)
        config = not ratings.valid or maximum <= 0 or minimum > maximum
        self.enabled = bool(enable and not (self.fault or config or self._restart_inhibit))
        effective_run = (run or jog) and self.enabled and not quick
        if jog:
            ref = self._v(122)
        if ref != 0 and not config:
            ref = copysign(clamp(abs(ref), minimum, maximum), ref)
        else:
            ref = 0.0
        self.reference = ref if forward else -ref
        target = self.reference if effective_run else 0.0
        if not self.enabled:
            self.frequency = 0.0
        else:
            self.frequency = self._ramp(target, dt, maximum, second)
        self.running = self.enabled and (effective_run or abs(self.frequency) > 1e-9)
        self.motor = calculate_motor(ratings, self.frequency, self.load, self.running)
        if self.enabled:
            self.enabled_hours += dt/3600
        self.energy_kwh += self.motor.electrical_w*dt/3.6e6
        direction = self.frequency > 0 if self.frequency != 0 else self.reference >= 0
        state = 2 if self.fault == 21 else 3 if self.fault else 5 if config else int(self.running)
        status = (int(run) << 1 | int(quick and self.enabled) << 4
                  | int(second) << 5 | int(config) << 6 | int(bool(self.alarm)) << 7
                  | int(self.running) << 8 | int(self.enabled) << 9
                  | int(direction) << 10 | int(jog and effective_run) << 11
                  | int(self.remote) << 12 | int(self.fault == 21) << 13
                  | int(bool(self.fault)) << 15)
        self.io.update_do([self._i(275), self._i(276)], abs(self.frequency),
                          self._v(288), self._v(287),
                          self.running and abs(self.frequency-self.reference) < 0.05,
                          self.remote, self.running, self.enabled and not self.running,
                          self.fault, self.alarm, direction,
                          self._raw(695) if self.transport else 0)
        ao_option = self._i(251)
        # Corrente e tensão nominais do inversor são representadas pelos dados do motor.
        fractions = {0: abs(self.reference)/max(maximum, 1e-9),
                     1: 0, 2: abs(self.frequency)/max(maximum, 1e-9),
                     5: self.motor.current/max(2*ratings.current, 1e-9),
                     8: self.motor.electrical_w/max(1.5*sqrt(3)*ratings.current*ratings.voltage, 1e-9),
                     11: self.motor.torque_percent/200,
                     18: self._v(696)/32767 if self.transport else 0,
                     19: self._v(697)/32767 if self.transport else 0,
                     20: self._v(698)/32767 if self.transport else 0}
        self.io.update_ao(fractions[ao_option], self._v(252), self._i(253))
        display = 600/ratings.frequency if ratings.frequency > 0 else 0
        normalized = self.frequency*8192/ratings.frequency if ratings.frequency > 0 else 0
        values = {1: abs(self.reference)*display, 2: abs(self.frequency)*display,
                  3: self.motor.current*10, 4: sqrt(2)*self.supply_voltage,
                  5: abs(self.frequency)*10, 6: state, 7: self.motor.voltage,
                  9: self.motor.torque_percent*10, 10: self.motor.electrical_w/100,
                  11: self.motor.power_factor*100, 12: self.io.di_word,
                  13: self.io.do_word, 14: self.io.ao_percent*10,
                  18: self.io.ai_percent*10, 43: self.enabled_hours*10,
                  44: self.energy_kwh, 48: self.alarm, 49: self.fault, 50: self.last_fault,
                  316: (2 if self._comm_error else 1) if self.transport is Source.RTU else 0,
                  680: status, 681: normalized,
                  800: int(self.transport is Source.TCP),
                  801: (5 if self._comm_error else 4 if self._last_telegram is not None else 2)
                       if self.transport is Source.TCP else 0}
        self.store.publish({address: int(clamp(round(value),
                             self.store.definition(address).minimum,
                             self.store.definition(address).maximum))
                            for address, value in values.items()})
