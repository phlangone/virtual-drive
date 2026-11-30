#include <Arduino.h>
#include <WiFi.h>
#include <time.h>
#include "VirtualDriveClient.h"
#include "root_ca.h"

// Diagnóstico opcional, somente leitura. Use uma sessão descartável.
const char* BRIDGE_URL = "SUA_URL";
const char* SESSION_TOKEN = "SEU_TOKEN";
constexpr bool INSECURE_TLS_FOR_WOKWI = false;
VirtualDriveClient drive;
bool active = false;

bool report(bool ok) {
    auto e = drive.lastError();
    Serial.printf("OK=%d | tipo=%d | HTTPClient=%d | TLS=%d | HTTP=%d | Bridge=%s | Modbus=%u | %lu ms simulados | %s | %s\n",
                  int(ok), int(e.kind), e.httpClientError, e.tlsError, e.httpStatus,
                  e.bridgeCode ? e.bridgeCode : "-", unsigned(e.modbusException),
                  (unsigned long)e.durationMs, e.reusedConnection ? "reutilizada" : "nova",
                  e.chunkedResponse ? "chunked" : "Content-Length/não identificado");
    if (!ok) drive.end();
    return ok;
}

void setup() {
    Serial.begin(115200);
    if (!strcmp(BRIDGE_URL, "SUA_URL") || !strcmp(SESSION_TOKEN, "SEU_TOKEN")) {
        Serial.println("Preencha URL e token.");
        return;
    }
    WiFi.mode(WIFI_STA);
    WiFi.begin("Wokwi-GUEST", "", 6);
    uint32_t start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) delay(500);
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Falha no Wi-Fi.");
        return;
    }
    if (INSECURE_TLS_FOR_WOKWI) {
        Serial.println("ATENÇÃO: servidor TLS não autenticado.");
        drive.allowInsecureTlsForDevelopment();
    } else {
        configTime(0, 0, "pool.ntp.org", "time.google.com");
        struct tm clock;
        if (!getLocalTime(&clock, 20000)) {
            Serial.println("Falha no NTP.");
            return;
        }
    }
    active = report(drive.begin(BRIDGE_URL, SESSION_TOKEN,
                                INSECURE_TLS_FOR_WOKWI ? nullptr : ROOT_CA)) && report(drive.health());
}

void loop() {
    if (active) {
        uint16_t frequency;
        active = report(drive.readHreg(5, &frequency));
        if (active) Serial.printf("P0005=%.1f Hz\n", frequency / 10.0);
    }
    delay(1000);
}
