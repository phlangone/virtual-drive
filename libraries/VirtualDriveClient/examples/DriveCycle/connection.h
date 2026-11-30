#pragma once
// Auxiliares locais do exemplo: Wi-Fi, credenciais via Serial e TLS.
#include <Arduino.h>
#include <WiFi.h>
#include <time.h>
#include <VirtualDriveClient.h>

// Recebe uma linha pelo USB sem ecoar seu conteúdo na porta serial.
inline bool readSerialLine(const char* prompt, char* buffer, size_t capacity) {
    Serial.println(prompt);
    const uint32_t start = millis();
    size_t length = 0;
    while (millis() - start < 60000) {
        const int byte = Serial.read();
        if (byte < 0) {
            delay(10);
        } else if (byte == '\n') {
            buffer[length] = '\0';
            return true;
        } else if (byte != '\r') {
            if (length == capacity - 1 || byte == 0) {
                break;
            }
            buffer[length++] = static_cast<char>(byte);
        }
    }
    Serial.println("Entrada serial ausente ou longa demais.");
    return false;
}

inline void clearInput(char* buffer, size_t size) {
    volatile char* bytes = buffer;
    for (size_t index = 0; index < size; ++index) {
        bytes[index] = 0;
    }
}

inline void reportError(VirtualDriveClient& drive, const char* operation) {
    const auto error = drive.lastError();
    Serial.printf("%s | cliente=%d HTTP=%d", operation, static_cast<int>(error.kind),
                  error.httpStatus);
    if (error.bridgeCode) {
        Serial.printf(" Bridge=%s", error.bridgeCode);
    }
    if (error.modbusException) {
        Serial.printf(" Modbus=%u", static_cast<unsigned>(error.modbusException));
    }
    Serial.println();
    if (error.writeOutcomeUnknown) {
        Serial.println("Escrita sem confirmação. Confira o simulador antes de emitir outro comando.");
    }
}

inline bool connectWiFi() {
    char ssid[33] = {};
    char password[65] = {};
    const bool ready = readSerialLine("Nome da rede Wi-Fi:", ssid, sizeof(ssid))
        && readSerialLine("Senha Wi-Fi (linha vazia para rede aberta):", password, sizeof(password));
    if (!ready) {
        clearInput(password, sizeof(password));
        return false;
    }

    WiFi.persistent(false);
    WiFi.mode(WIFI_STA);
    WiFi.begin(ssid, password);
    clearInput(password, sizeof(password));
    const uint32_t start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
        delay(250);
    }
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Tempo limite de conexão Wi-Fi.");
        return false;
    }
    return true;
}

inline bool configureBridge(VirtualDriveClient& drive, const char* url, const char* ca,
                            const char* ntpServer, bool useHttp) {
    if (useHttp) {
        drive.allowHttpForDevelopment();
    } else {
        // O relógio precisa estar correto para validar a vigência do certificado.
        configTime(0, 0, ntpServer);
        struct tm clock;
        if (!getLocalTime(&clock, 10000)) {
            Serial.println("Sincronização do relógio falhou.");
            return false;
        }
    }
    char token[129] = {};
    if (!readSerialLine("Token da sessão do Bridge:", token, sizeof(token))) {
        clearInput(token, sizeof(token));
        return false;
    }
    const bool configured = drive.begin(url, token, useHttp ? nullptr : ca);
    clearInput(token, sizeof(token));
    if (!configured) {
        reportError(drive, "Configuração do Bridge");
        return false;
    }
    return true;
}
