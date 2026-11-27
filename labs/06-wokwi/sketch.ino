#include <Arduino.h>
#include <WiFi.h>
#include <time.h>

#include "VirtualDriveClient.h"
#include "root_ca.h"

/**
 * Configurações
 */

const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";

// Use a URL completa anunciada pelo Bridge, incluindo /api/v1.
const char* BRIDGE_URL = "SUA_URL";
const char* SESSION_TOKEN = "SEU_TOKEN";

// Ative somente no Wokwi com dados fictícios e token descartável.
constexpr bool INSECURE_TLS_FOR_WOKWI = false;
constexpr bool SHOW_REQUEST_TIMING = false;

constexpr uint16_t P_FREQ    = 5;
constexpr uint16_t P_ACCEL   = 100;
constexpr uint16_t P_DECEL   = 101;
constexpr uint16_t P_STATUS  = 680;
constexpr uint16_t P_CONTROL = 684;

constexpr uint16_t RUN_FORWARD = 0x0017;
constexpr uint16_t RUN_REVERSE = 0x0013;
constexpr uint16_t STOP        = 0x0012;
constexpr uint16_t REF_30HZ    = 4096;  // 8192 equivale aos 60 Hz nominais.
constexpr uint32_t SAMPLE_INTERVAL_MS = 500;

VirtualDriveClient drive;
bool experimentOk = false;
uint16_t statusWord = 0;
uint16_t frequency = 0;  // Resolução de 0,1 Hz.
int16_t normalizedSpeed = 0;

/**
 * Aplicação principal
 */

void setup() {
    Serial.begin(115200);
    if (strcmp(BRIDGE_URL, "SUA_URL") == 0 || strcmp(SESSION_TOKEN, "SEU_TOKEN") == 0) {
        Serial.println("Preencha BRIDGE_URL e SESSION_TOKEN no sketch.");
        return;
    }

    if (!connectWiFi() || !waitForServer()) {
        return;
    }

    experimentOk = runExperiment();
    if (!experimentOk) drive.end();
    Serial.println(experimentOk ? "Ensaio concluído. Monitorando." : "Ensaio interrompido. Confira o VirtualDrive.");
}

void loop() {
    // Após o ciclo, só há leituras. Uma falha encerra as requisições.
    if (experimentOk) {
        experimentOk = readMotorStatus();
        if (!experimentOk) drive.end();
    }
    delay(SAMPLE_INTERVAL_MS);
}

/**
 * Sequência experimental
 */

bool runExperiment() {
    Serial.println("Configurando rampas de 5 s.");
    if (!configureRamps(50, 50)) {
        return false;
    }

    Serial.println("Giro direto a 30 Hz.");
    if (!setMotor(RUN_FORWARD, REF_30HZ) || !monitorMotor(10000) || !checkSpeed(300, 4096)
        || !(statusWord & (1U << 8))) {
        return false;
    }

    Serial.println("Giro reverso a 30 Hz.");
    if (!setMotor(RUN_REVERSE, REF_30HZ) || !monitorMotor(12000) || !checkSpeed(300, -4096)
        || !(statusWord & (1U << 8))) {
        return false;
    }

    Serial.println("Parada por rampa.");
    return stopMotor() && monitorMotor(7000) && checkSpeed(0, 0) && !(statusWord & (1U << 8));
}

/**
 * Operações do inversor
 */

// FC06 ajusta P0100 e P0101 em décimos de segundo. FC03 confirma os valores.
bool configureRamps(uint16_t acceleration, uint16_t deceleration) {
    uint16_t values[2];
    if (!drive.writeHreg(P_ACCEL, acceleration) || !drive.writeHreg(P_DECEL, deceleration)
        || !drive.readHreg(P_ACCEL, values, 2)) {
        reportError();
        return false;
    }
    return values[0] == acceleration && values[1] == deceleration;
}

// FC16 envia P0684 e P0685 juntos, com comando e referência na mesma transação.
bool setMotor(uint16_t control, uint16_t reference) {
    const uint16_t values[] = {control, reference};
    if (!drive.writeHreg(P_CONTROL, values, 2)) {
        reportError();
        return false;
    }
    reportTiming("FC16 P0684/P0685");
    return true;
}

// FC06 solicita parada por rampa mantendo a habilitação geral.
bool stopMotor() {
    if (!drive.writeHreg(P_CONTROL, STOP)) {
        reportError();
        return false;
    }
    reportTiming("FC06 P0684");
    return true;
}

bool readMotorStatus() {
    uint16_t values[2];
    if (!drive.readHreg(P_STATUS, values, 2)) {
        reportError();
        return false;
    }
    reportTiming("FC03 P0680/P0681");
    if (!drive.readHreg(P_FREQ, &frequency)) {
        reportError();
        return false;
    }
    reportTiming("FC03 P0005");

    statusWord = values[0];
    // P0681 representa a velocidade com sinal. P0005 mostra a magnitude.
    normalizedSpeed = static_cast<int16_t>(values[1]);
    Serial.printf("P0680=0x%04X | P0681=%d | P0005=%.1f Hz\n",
                  static_cast<unsigned>(statusWord), normalizedSpeed, frequency / 10.0);
    return true;
}

bool monitorMotor(uint32_t duration) {
    const uint32_t start = millis();
    while (millis() - start < duration) {
        if (!readMotorStatus()) {
            return false;
        }
        delay(SAMPLE_INTERVAL_MS);
    }
    return readMotorStatus();
}

bool checkSpeed(uint16_t expectedFrequency, int16_t expectedSpeed) {
    return frequency == expectedFrequency && normalizedSpeed == expectedSpeed;
}

/**
 * Comunicação
 */

bool connectWiFi() {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD, 6);
    Serial.print("Conectando ao Wi-Fi");
    const uint32_t start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
        delay(500);
        Serial.print(".");
    }
    Serial.println();
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Wi-Fi indisponível.");
        return false;
    }
    Serial.print("IP do ESP32: ");
    Serial.println(WiFi.localIP());

    // A hora correta permite verificar a validade dos certificados HTTPS.
    configTime(0, 0, "pool.ntp.org", "time.google.com");
    struct tm clock;
    if (!getLocalTime(&clock, 20000)) {
        Serial.println("Não foi possível sincronizar o relógio para HTTPS.");
        return false;
    }
    return true;
}

bool waitForServer() {
    Serial.println("Verificando Bridge e VirtualDrive por HTTPS...");
    if (INSECURE_TLS_FOR_WOKWI) {
        Serial.println("ATENÇÃO: HTTPS sem validação da identidade do servidor.");
        drive.allowInsecureTlsForDevelopment();
    }
    if (!drive.begin(BRIDGE_URL, SESSION_TOKEN, INSECURE_TLS_FOR_WOKWI ? nullptr : ROOT_CA)) {
        Serial.println("Confira a URL HTTPS com /api/v1 e o token da sessão.");
        return false;
    }

    uint16_t ramp;
    if (!drive.health()) {
        reportError();
        drive.end();
        return false;
    }
    reportTiming("Health");
    if (!drive.readHreg(P_ACCEL, &ramp) || !drive.readHreg(P_FREQ, &frequency)) {
        reportError();
        drive.end();
        return false;
    }
    Serial.printf("VirtualDrive conectado | P0100=%.1f s | P0005=%.1f Hz\n",
                  ramp / 10.0, frequency / 10.0);
    return true;
}

void reportTiming(const char* operation) {
    if (SHOW_REQUEST_TIMING) {
        const auto result = drive.lastError();
        Serial.printf("%s | %lu ms simulados | conexão %s | %s\n", operation,
                      static_cast<unsigned long>(result.durationMs),
                      result.reusedConnection ? "reutilizada" : "nova",
                      result.chunkedResponse ? "chunked" : "Content-Length");
    }
}

void reportError() {
    const auto error = drive.lastError();
    Serial.printf("Falha | tipo=%u | HTTPClient=%d | TLS=%d | HTTP=%d | Bridge=%s | Modbus=%u | %lu ms simulados\n",
                  static_cast<unsigned>(error.kind), error.httpClientError, error.tlsError, error.httpStatus,
                  error.bridgeCode ? error.bridgeCode : "-", static_cast<unsigned>(error.modbusException),
                  static_cast<unsigned long>(error.durationMs));
    if (error.writeOutcomeUnknown) {
        Serial.println("Escrita sem confirmação. Confira o VirtualDrive antes de reiniciar.");
    }
}
