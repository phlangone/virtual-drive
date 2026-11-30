#include <Arduino.h>
#include <VirtualDriveClient.h>
#include "connection.h"

// Configure a URL, o PEM confiável e o servidor NTP.
// Wi-Fi e token são informados no Monitor Serial após gravar.
const char* BRIDGE_URL = "https://bridge.example.invalid/api/v1";
const char* ROOT_CA = "";
const char* NTP_SERVER = "ntp.example.invalid";
constexpr bool USE_HTTP_DEV = false;  // HTTP somente em laboratório isolado.
VirtualDriveClient drive;
bool monitoring = false;

constexpr uint16_t P_FREQ = 5;
constexpr uint16_t P_ACCEL = 100;
constexpr uint16_t P_DECEL = 101;
constexpr uint16_t P_STATUS = 680;
constexpr uint16_t P_CONTROL = 684;
constexpr uint16_t RUN_FORWARD = 0x0017;
constexpr uint16_t RUN_REVERSE = 0x0013;
constexpr uint16_t STOP = 0x0012;
constexpr uint16_t REF_30HZ = 4096;  // P0403 = 60 Hz

void setup() {
    Serial.begin(115200);
    if (!connectWiFi() || !configureBridge(drive, BRIDGE_URL, ROOT_CA, NTP_SERVER, USE_HTTP_DEV))
        return;
    monitoring = runCycle();
    if (!monitoring) drive.end();
    Serial.println(monitoring ? "Ciclo concluído. Monitorando." : "Ciclo interrompido. Confira o simulador.");
}

void loop() {
    if (monitoring && !readMotorStatus()) {
        monitoring = false;
        drive.end();
    }
    delay(500);
}

bool runCycle() {
    if (!readMotorStatus()) return false;

    // FC06: rampas de 5 s.
    if (!check(drive.writeHreg(P_ACCEL, 50))) return false;
    if (!check(drive.writeHreg(P_DECEL, 50))) return false;

    // FC16: comando e referência em uma única transação.
    Serial.println("Giro horário a 30 Hz.");
    uint16_t forward[] = {RUN_FORWARD, REF_30HZ};
    if (!check(drive.writeHreg(P_CONTROL, forward, 2))) return false;
    if (!monitorMotor(10000)) return false;

    Serial.println("Giro anti-horário a 30 Hz.");
    uint16_t reverse[] = {RUN_REVERSE, REF_30HZ};
    if (!check(drive.writeHreg(P_CONTROL, reverse, 2))) return false;
    if (!monitorMotor(12000)) return false;

    Serial.println("Parada por rampa.");
    if (!check(drive.writeHreg(P_CONTROL, STOP))) return false;
    return monitorMotor(7000);
}

bool readMotorStatus() {
    uint16_t status[2], frequency;
    // FC03: estado, velocidade com sinal e frequência (0,1 Hz).
    if (!check(drive.readHreg(P_STATUS, status, 2))) return false;
    if (!check(drive.readHreg(P_FREQ, &frequency))) return false;
    int32_t speed = status[1] >= 32768 ? int32_t(status[1]) - 65536 : status[1];
    Serial.printf("P0680=0x%04X | P0681=%ld | P0005=%.1f Hz\n",
                  unsigned(status[0]), long(speed), frequency / 10.0);
    return true;
}

bool monitorMotor(uint32_t duration) {
    uint32_t start = millis();
    while (millis() - start < duration) {
        if (!readMotorStatus()) return false;
        delay(500);
    }
    return readMotorStatus();
}

bool check(bool ok) {
    if (!ok) reportError(drive, "Operação Modbus");
    return ok;
}
