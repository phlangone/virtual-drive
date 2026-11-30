#include <Arduino.h>
#include <WiFi.h>
#include <time.h>
#include "VirtualDriveClient.h"
#include "root_ca.h"

// Copie a URL completa (/api/v1) e o token da sessão do VirtualDrive.
const char* BRIDGE_URL = "SUA_URL";
const char* SESSION_TOKEN = "SEU_TOKEN";
// Somente para o simulador: sem autenticar o servidor TLS.
constexpr bool INSECURE_TLS_FOR_WOKWI = false;

// Registradores e comandos do CFW500 (endereços base zero).
constexpr uint16_t P_FREQ = 5;
constexpr uint16_t P_ACCEL = 100;
constexpr uint16_t P_DECEL = 101;
constexpr uint16_t P_STATUS = 680;
constexpr uint16_t P_CONTROL = 684;
constexpr uint16_t RUN_FORWARD = 0x0017;
constexpr uint16_t RUN_REVERSE = 0x0013;
constexpr uint16_t STOP = 0x0012;
constexpr uint16_t REF_30HZ = 4096;  // 8192 = 60 Hz nominais

VirtualDriveClient drive;
bool monitoring = false;

void setup() {
    Serial.begin(115200);
    if (!connectWiFi() || !connectDrive()) {
        drive.end();
        return;
    }
    monitoring = runCycle();
    if (!monitoring) drive.end();
    Serial.println(monitoring ? "Ciclo concluído. Monitorando." : "Ciclo interrompido. Confira o VirtualDrive.");
}

void loop() {
    // Após o ciclo, somente leituras. Não repetir operações após erro.
    if (monitoring && !readMotorStatus()) {
        monitoring = false;
        drive.end();
    }
    delay(500);
}

bool runCycle() {
    // Verifica o acesso ao simulador antes de escrever.
    if (!readMotorStatus()) return false;

    // FC06: rampas de 5 s (resolução de 0,1 s).
    Serial.println("Configurando rampas de 5 s.");
    if (!check(drive.writeHreg(P_ACCEL, 50))) return false;
    if (!check(drive.writeHreg(P_DECEL, 50))) return false;

    // FC16: comando e referência na mesma transação.
    Serial.println("Giro horário a 30 Hz.");
    uint16_t forward[] = {RUN_FORWARD, REF_30HZ};
    if (!check(drive.writeHreg(P_CONTROL, forward, 2))) return false;
    if (!monitorMotor(10000)) return false;

    Serial.println("Giro anti-horário a 30 Hz.");
    uint16_t reverse[] = {RUN_REVERSE, REF_30HZ};
    if (!check(drive.writeHreg(P_CONTROL, reverse, 2))) return false;
    if (!monitorMotor(12000)) return false;

    // FC06: parada por rampa, mantendo a habilitação geral.
    Serial.println("Parada por rampa.");
    if (!check(drive.writeHreg(P_CONTROL, STOP))) return false;
    return monitorMotor(7000);
}

bool readMotorStatus() {
    uint16_t status[2], frequency;
    // FC03: estado, velocidade normalizada e frequência de saída.
    if (!check(drive.readHreg(P_STATUS, status, 2))) return false;
    if (!check(drive.readHreg(P_FREQ, &frequency))) return false;

    // P0681 usa complemento de dois; P0005 é a magnitude em 0,1 Hz.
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

bool connectWiFi() {
    if (!strcmp(BRIDGE_URL, "SUA_URL") || !strcmp(SESSION_TOKEN, "SEU_TOKEN")) {
        Serial.println("Preencha BRIDGE_URL e SESSION_TOKEN.");
        return false;
    }
    WiFi.mode(WIFI_STA);
    WiFi.begin("Wokwi-GUEST", "", 6);
    uint32_t start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) delay(500);
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Falha no Wi-Fi.");
        return false;
    }
    return true;
}

bool connectDrive() {
    if (INSECURE_TLS_FOR_WOKWI) {
        Serial.println("ATENÇÃO: HTTPS sem validação da identidade do servidor.");
        drive.allowInsecureTlsForDevelopment();
    } else {
        // O relógio correto é necessário para validar certificados.
        configTime(0, 0, "pool.ntp.org", "time.google.com");
        struct tm clock;
        if (!getLocalTime(&clock, 20000)) {
            Serial.println("Falha na sincronização do relógio.");
            return false;
        }
    }
    return check(drive.begin(BRIDGE_URL, SESSION_TOKEN,
                            INSECURE_TLS_FOR_WOKWI ? nullptr : ROOT_CA)) && check(drive.health());
}

bool check(bool ok) {
    if (!ok) {
        auto error = drive.lastError();
        Serial.printf("Falha de comunicação | tipo=%d HTTP=%d\n", int(error.kind), error.httpStatus);
        if (error.writeOutcomeUnknown)
            Serial.println("Escrita sem confirmação. Confira o simulador antes de reiniciar.");
    }
    return ok;
}
