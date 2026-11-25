"""Modelo determinístico simplificado de motor V/f escalar (não é um solucionador físico)."""
from dataclasses import dataclass
from math import copysign, pi, sqrt


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


@dataclass(frozen=True)
class MotorRatings:
    frequency: float
    voltage: float
    current: float
    speed: float
    power_w: float
    efficiency: float
    poles: int = 4

    @property
    def valid(self) -> bool:
        return (self.frequency > 0 and self.voltage > 0 and self.current > 0
                and 0 < self.speed <= 120 * self.frequency / self.poles
                and self.power_w > 0 and 0 < self.efficiency <= 1)


@dataclass(frozen=True)
class MotorTelemetry:
    rpm: float = 0.0
    voltage: float = 0.0
    current: float = 0.0
    torque_nm: float = 0.0
    torque_percent: float = 0.0
    mechanical_w: float = 0.0
    electrical_w: float = 0.0
    power_factor: float = 0.0


def calculate_motor(ratings: MotorRatings, frequency: float, load: float,
                    energized: bool) -> MotorTelemetry:
    if not ratings.valid or not energized or frequency == 0:
        return MotorTelemetry()
    f = abs(frequency)
    load = clamp(load, 0, 1)
    synchronous = 120 * f / ratings.poles
    rated_sync = 120 * ratings.frequency / ratings.poles
    slip = clamp(load * (rated_sync - ratings.speed) / rated_sync, 0, 0.2)
    rpm = copysign(synchronous * (1 - slip), frequency)
    voltage = ratings.voltage * min(f / ratings.frequency, 1)
    torque_fraction = load * min(1, ratings.frequency / f)
    nominal_torque = ratings.power_w / (2 * pi * ratings.speed / 60)
    torque = torque_fraction * nominal_torque
    i0 = 0.4 * ratings.current
    current = sqrt(i0**2 + load**2 * (ratings.current**2 - i0**2))
    mechanical = abs(torque * rpm * 2 * pi / 60)
    # Calibração provisória de perdas a vazio: 5% da potência nominal do eixo.
    losses = 0.05 * ratings.power_w * min(f / ratings.frequency, 1) * (1-load)
    apparent = sqrt(3) * voltage * current
    electrical = min(mechanical / ratings.efficiency + losses, apparent)
    return MotorTelemetry(rpm, voltage, current, torque, 100*torque_fraction,
                          mechanical, electrical,
                          electrical / apparent if apparent else 0.0)
