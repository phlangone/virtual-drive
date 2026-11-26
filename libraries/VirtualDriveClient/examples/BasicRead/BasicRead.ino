#include <Arduino.h>
#include <WiFi.h>
#include <VirtualDriveClient.h>

/**
 * Configurações
 */

// Endereços fictícios. Digite as credenciais no Monitor Serial após a gravação.
const char* BRIDGE_URL = "https://bridge.example.invalid/api/v1";
const char* ROOT_CA = "";  // PEM da CA que assina o certificado do servidor.
const char* NTP_SERVER = "ntp.example.invalid";
constexpr bool USE_HTTP_DEV = false;

VirtualDriveClient drive;
constexpr uint16_t P_FREQ = 5;
bool monitoring = false;


/**
 * Aplicação principal
 */

void setup() {
    Serial.begin(115200);
    monitoring = connectWiFi() && configureBridge();
}

void loop() {
    if (monitoring) {
        uint16_t frequency = 0;
        if (drive.readHreg(P_FREQ, &frequency)) {
            Serial.printf("P0005 = %.1f Hz\n", frequency / 10.0);
        } else {
            reportError("Leitura de P0005");
            drive.end();
            monitoring = false;
        }
    }
    delay(1000);
}


/**
 * Comunicação do ESP32
 */

bool connectWiFi() {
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

bool configureBridge() {
    if (USE_HTTP_DEV) {
        drive.allowHttpForDevelopment();
    } else {
        // O relógio precisa estar correto para validar a vigência do certificado.
        configTime(0, 0, NTP_SERVER);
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
    const bool configured = drive.begin(BRIDGE_URL, token, USE_HTTP_DEV ? nullptr : ROOT_CA);
    clearInput(token, sizeof(token));
    if (!configured) {
        reportError("Configuração do Bridge");
        return false;
    }
    return true;
}

// Recebe uma linha pelo USB sem ecoar seu conteúdo na porta serial.
bool readSerialLine(const char* prompt, char* buffer, size_t capacity) {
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

void clearInput(char* buffer, size_t size) {
    volatile char* bytes = buffer;
    for (size_t index = 0; index < size; ++index) {
        bytes[index] = 0;
    }
}

void reportError(const char* operation) {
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
