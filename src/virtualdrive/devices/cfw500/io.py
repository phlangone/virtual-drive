"""Terminais lógicos e condicionamento de sinal analógico."""
from math import exp, isfinite

from .motor import clamp


class VirtualIO:
    def __init__(self):
        self._di = [False] * 4
        self._ai_value = 0.0
        self._ai_unit = "V"
        self.ai_percent = 0.0
        self.do = (False, False)
        self._last_do_functions = (None, None)
        self.ao_percent = 0.0
        self.ao_value = 0.0
        self.ao_unit = "V"

    @property
    def di(self):
        return tuple(self._di)

    def set_di(self, channel: int, active: bool):
        if type(channel) is not int or not 1 <= channel <= 4:
            raise ValueError("DI channel must be 1..4")
        if type(active) is not bool:
            raise ValueError("DI state must be boolean")
        self._di[channel-1] = active

    def set_ai(self, value: float, unit: str = "V"):
        if unit not in ("V", "mA") or not isfinite(value):
            raise ValueError("AI requires a finite voltage or current")
        if not 0 <= value <= (10 if unit == "V" else 20):
            raise ValueError("AI signal outside physical range")
        self._ai_value, self._ai_unit = float(value), unit

    @property
    def di_word(self):
        return sum(int(active) << i for i, active in enumerate(self._di))

    @property
    def do_word(self):
        return sum(int(active) << i for i, active in enumerate(self.do))

    def signals(self, functions):
        # Atribuições múltiplas usam OU lógico neste modelo educacional.
        return {function: any(active for active, f in zip(self._di, functions)
                              if f == function) for function in functions}

    def update_ai(self, dt, mode, gain, offset, filter_time):
        if mode in (1, 3):
            # Modo exclusivo de corrente. Sinal incompatível é tratado como entrada zero.
            signal = self._ai_value if self._ai_unit == "mA" else 0.0
            fraction = clamp((signal-4)/16, 0, 1)
        else:
            fraction = self._ai_value / (10 if self._ai_unit == "V" else 20)
        if mode in (2, 3):
            fraction = 1-fraction
        target = clamp((100*fraction + offset)*gain, -100, 100)
        if filter_time == 0:
            self.ai_percent = target
        else:
            self.ai_percent += (target-self.ai_percent)*(1-exp(-dt/filter_time))

    def update_do(self, functions, frequency, threshold, hysteresis,
                  at_reference, remote, running, ready, fault, alarm,
                  forward, network_word):
        states = {
            0: False, 4: at_reference, 10: remote, 11: running, 12: ready,
            13: not fault, 21: running and forward, 26: bool(fault),
            35: not alarm, 36: not (fault or alarm),
            52: running and not forward,
        }
        outputs = []
        for i, function in enumerate(functions):
            if function == 2:
                old = self.do[i] if self._last_do_functions[i] == 2 else False
                level = max(0, threshold-hysteresis) if old else threshold+hysteresis
                value = frequency > level if not old else frequency >= level and frequency > 0
            elif function == 20:
                value = bool(network_word & (1 << i))
            else:
                value = states[function]
            outputs.append(value)
        self.do = tuple(outputs)
        self._last_do_functions = tuple(functions)

    def update_ao(self, fraction, gain, mode):
        ratio = clamp(fraction * gain, 0, 1)
        # Percentual representa fração comandada, antes da inversão elétrica.
        self.ao_percent = 100*ratio
        lo, hi, unit = (
            (0, 10, "V"), (0, 20, "mA"), (4, 20, "mA"),
            (10, 0, "V"), (20, 0, "mA"), (20, 4, "mA"),
        )[mode]
        self.ao_value = lo + (hi-lo)*ratio
        self.ao_unit = unit
