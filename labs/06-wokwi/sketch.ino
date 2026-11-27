#include <Arduino.h>
#include <WiFi.h>
#include <time.h>
#include <mbedtls/version.h>

#include "VirtualDriveClient.h"
#include "root_ca.h"
#include "tls_policy.h"

/**
 * Configuração
 */

constexpr uint16_t P_FREQ = 5;
constexpr uint16_t P_ACCEL = 100;
constexpr uint16_t P_DECEL = 101;
constexpr uint16_t P_STATUS = 680;
constexpr uint16_t P_CONTROL = 684;

constexpr uint16_t RUN_FORWARD = 23;
constexpr uint16_t RUN_REVERSE = 19;
constexpr uint16_t STOP = 18;
constexpr uint16_t REFERENCE_30_HZ = 4096;
constexpr uint32_t SAMPLE_INTERVAL_MS = 500;
constexpr uint32_t INPUT_TIMEOUT_MS = 180000;
constexpr char EXPECTED_IDF_BUILD[] = "v5.5.6-436-ga45de8ccca1";

VirtualDriveClient drive;
bool cycleAvailable = false;

/**
 * Aplicação principal
 */

void setup() {
    Serial.begin(115200);
    Serial.printf("LAB06 | Arduino %s | ESP-IDF %s | Mbed TLS %s | TLS 1.2\n",
                  ESP_ARDUINO_VERSION_STR, ESP.getSdkVersion(), MBEDTLS_VERSION_STRING);
    if (strcmp(ESP.getSdkVersion(), EXPECTED_IDF_BUILD) != 0
        || mbedtls_version_get_number() != MBEDTLS_VERSION_NUMBER || !ROOT_CA[0]) {
        Serial.println("Build TLS divergente ou CA ausente. Consulte o roteiro.");
        return;
    }

    if (!connectNetwork()) {
        return;
    }

    char url[100] = {};
    Serial.println("Informe a URL HTTPS do Bridge com /api/v1:");
    if (!readLine(url, sizeof(url)) || !validBridgeUrl(url)) {
        Serial.println("URL rejeitada.");
        return;
    }
    if (!checkUnauthorized(url)) {
        return;
    }

    char token[44] = {};
    Serial.println("Informe o token da sessão:");
    const bool configured = readLine(token, sizeof(token)) && strlen(token) == 43
        && drive.begin(url, token, ROOT_CA);
    clearInput(token, sizeof(token));
    if (!configured) {
        Serial.println("Sessão não configurada.");
        return;
    }

    uint16_t ramp = 0;
    uint16_t frequency = 0;
    if (!drive.health() || !drive.readHreg(P_ACCEL, &ramp) || !drive.readHreg(P_FREQ, &frequency)) {
        reportError();
        drive.end();
        return;
    }
    Serial.printf("Leitura inicial: P0100=%u P0005=%u\n",
                  static_cast<unsigned>(ramp), static_cast<unsigned>(frequency));
    Serial.println("Envie 'ciclo' para executar uma vez, ou 'sair' para encerrar.");
    cycleAvailable = true;
}

void loop() {
    if (!cycleAvailable) {
        delay(250);
        return;
    }

    char command[16] = {};
    const bool received = readLine(command, sizeof(command));
    cycleAvailable = false;
    if (received && strcmp(command, "ciclo") == 0) {
        Serial.println(runCycle() ? "Ciclo concluído." : "Ciclo interrompido. Confira a GUI e o watchdog.");
    } else {
        Serial.println("Sessão encerrada sem partida.");
    }
    drive.end();
}

/**
 * Sequência experimental
 */

bool runCycle() {
    uint16_t ramps[2] = {};
    if (!drive.writeHreg(P_ACCEL, 50) || !drive.writeHreg(P_DECEL, 50)
        || !drive.readHreg(P_ACCEL, ramps, 2)) {
        reportError();
        return false;
    }
    if (ramps[0] != 50 || ramps[1] != 50) {
        Serial.println("Rampas divergentes.");
        return false;
    }

    Serial.println("Giro direto.");
    if (!setMotor(RUN_FORWARD) || !monitorMotor(10000, 300, 4096, true)) {
        return false;
    }
    Serial.println("Giro reverso.");
    if (!setMotor(RUN_REVERSE) || !monitorMotor(12000, 300, -4096, true)) {
        return false;
    }
    Serial.println("Parada por rampa.");
    if (!drive.writeHreg(P_CONTROL, STOP)) {
        reportError();
        return false;
    }
    return monitorMotor(7000, 0, 0, false);
}

bool setMotor(uint16_t control) {
    const uint16_t values[] = {control, REFERENCE_30_HZ};
    if (!drive.writeHreg(P_CONTROL, values, 2)) {
        reportError();
        return false;
    }
    return true;
}

bool monitorMotor(uint32_t duration, uint16_t expectedFrequency, int32_t expectedSpeed, bool running) {
    const uint32_t start = millis();
    do {
        const uint32_t sent = millis();
        uint16_t status[2] = {};
        uint16_t frequency = 0;
        if (!drive.readHreg(P_STATUS, status, 2) || !drive.readHreg(P_FREQ, &frequency)) {
            reportError();
            return false;
        }

        // P0681 é normalizado com sinal. P0005 é magnitude em décimos de Hz.
        const int32_t speed = status[1] >= 32768 ? static_cast<int32_t>(status[1]) - 65536 : status[1];
        const uint32_t received = millis();
        Serial.printf("sim=%lu ms | amostra=%lu ms | P0680=0x%04X | P0681=%ld | P0005=%u\n",
                      static_cast<unsigned long>(received), static_cast<unsigned long>(received - sent),
                      static_cast<unsigned>(status[0]), static_cast<long>(speed),
                      static_cast<unsigned>(frequency));

        if (received - start >= duration) {
            const bool matched = speed == expectedSpeed && frequency == expectedFrequency
                && static_cast<bool>(status[0] & (1U << 8)) == running;
            if (!matched) {
                Serial.println("Telemetria divergente no fim da etapa.");
            }
            return matched;
        }
        delay(SAMPLE_INTERVAL_MS);
    } while (true);
}

/**
 * Rede, autenticação e entrada serial
 */

bool connectNetwork() {
    WiFi.mode(WIFI_STA);
    WiFi.begin("Wokwi-GUEST", "", 6);
    const uint32_t start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
        delay(250);
    }
    if (WiFi.status() != WL_CONNECTED || WiFi.localIP() != IPAddress(10, 10, 0, 2)) {
        Serial.println("Gateway público não confirmado.");
        return false;
    }
    configTime(0, 0, "pool.ntp.org", "time.google.com");
    struct tm clock;
    if (!getLocalTime(&clock, 20000) || clock.tm_year < 126) {
        Serial.println("Relógio indisponível para validar TLS.");
        return false;
    }
    return true;
}

bool validBridgeUrl(const char* url) {
    const char prefix[] = "https://";
    const char domain[] = ".trycloudflare.com/api/v1";
    if (strncmp(url, prefix, sizeof(prefix) - 1) != 0) {
        return false;
    }
    const char* label = url + sizeof(prefix) - 1;
    const char* dot = strchr(label, '.');
    if (!dot || dot == label || dot - label > 63 || strcmp(dot, domain) != 0) {
        return false;
    }
    for (const char* cursor = label; cursor < dot; ++cursor) {
        const char c = *cursor;
        const bool alnum = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
        if (!alnum && (c != '-' || cursor == label || cursor == dot - 1)) {
            return false;
        }
    }
    return true;
}

bool checkUnauthorized(const char* url) {
    if (!drive.begin(url, "token-ficticio-invalido", ROOT_CA)) {
        return false;
    }
    const bool authorized = drive.health();
    const auto error = drive.lastError();
    drive.end();
    if (authorized || error.httpStatus != 401 || error.bridgeCode == nullptr
        || strcmp(error.bridgeCode, "unauthorized") != 0) {
        Serial.println("TLS ou rejeição do token fictício não confirmados. Ensaio interrompido.");
        return false;
    }
    Serial.println("TLS estabelecido e token fictício recusado (401).");
    return true;
}

bool readLine(char* buffer, size_t capacity) {
    const uint32_t start = millis();
    size_t length = 0;
    while (millis() - start < INPUT_TIMEOUT_MS) {
        const int byte = Serial.read();
        if (byte < 0) {
            delay(10);
        } else if (byte == '\n') {
            buffer[length] = '\0';
            return length != 0;
        } else if (byte != '\r') {
            if (byte < 32 || byte > 126 || length == capacity - 1) {
                break;
            }
            buffer[length++] = static_cast<char>(byte);
        }
    }
    return false;
}

void clearInput(char* buffer, size_t size) {
    volatile char* bytes = buffer;
    while (size--) {
        *bytes++ = 0;
    }
}

void reportError() {
    const auto error = drive.lastError();
    Serial.printf("Falha: tipo=%u HTTP=%d Bridge=%s Modbus=%u\n",
                  static_cast<unsigned>(error.kind), error.httpStatus,
                  error.bridgeCode ? error.bridgeCode : "-",
                  static_cast<unsigned>(error.modbusException));
    if (error.writeOutcomeUnknown) {
        Serial.println("Escrita incerta. Confira a GUI antes de qualquer novo comando.");
    }
}
