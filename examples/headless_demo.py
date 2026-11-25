"""Executar inversor simulado em processo Python, sem abrir serial/TCP."""
from virtualdrive.core.parameters import Source
from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset


def main():
    drive = DriveModel(Preset.RTU_READY)
    drive.write_engineering(100, 5.0)
    drive.write_engineering(101, 5.0)
    drive.write_raw(682, [0x0017, 4096], source=Source.RTU)
    print("time(s) | Hz    | rpm   | A    | status")
    for second in range(9):
        if second == 5:
            drive.write_raw(682, [0x0016], source=Source.RTU)
        for _ in range(50):
            drive.tick(0.02)
        print(f"{second+1:7} | {drive.frequency:5.1f} | "
              f"{drive.motor.rpm:5.0f} | {drive.motor.current:4.1f} | "
              f"0x{drive.store.read_raw(680)[0]:04X}")


if __name__ == "__main__":
    main()
