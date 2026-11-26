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
constexpr uint16_t P_FREQ    = 5;
constexpr uint16_t P_ACCEL   = 100;
constexpr uint16_t P_DECEL   = 101;
constexpr uint16_t P_STATUS  = 680;
constexpr uint16_t P_CONTROL = 684;

constexpr uint16_t RUN_FORWARD = 0x0017;
constexpr uint16_t RUN_REVERSE = 0x0013;
constexpr uint16_t STOP        = 0x0012;
constexpr uint16_t REF_30HZ    = 4096;
constexpr uint32_t POLL_MS     = 500;

bool monitoring = false;
uint16_t statusWord = 0;
uint16_t frequency = 0;
int32_t normalizedSpeed = 0;


/**
 * Aplicação principal
 */

void setup() {
    Serial.begin(115200);
    if (!connectWiFi() || !configureBridge()) {
        return;
    }
    monitoring = runExperiment();
    if (monitoring) {
        Serial.println("Ciclo concluído. Apenas monitoramento.");
    } else {
        Serial.println("Ciclo interrompido. Confira o motor e o watchdog na GUI.");
        drive.end();
    }
}

void loop() {
    if (monitoring && !readMotorStatus()) {
        monitoring = false;
        drive.end();
    }
    delay(POLL_MS);
}


/**
 * Sequência experimental
 */

bool runExperiment() {
    uint16_t initialRamp;
    if (!drive.readHreg(P_ACCEL, &initialRamp)) {
        reportError("Leitura inicial de P0100");
        return false;
    }
    Serial.printf("P0100 inicial = %u\n", static_cast<unsigned>(initialRamp));

    if (!configureRamps(50) ||
        !setMotor(RUN_FORWARD) || !monitorMotor(10000) || !checkSpeed(300, 4096) ||
        !setMotor(RUN_REVERSE) || !monitorMotor(12000) || !checkSpeed(300, -4096)) {
        return false;
    }
    if (!drive.writeHreg(P_CONTROL, STOP)) {
        reportError("Parada por rampa");
        return false;
    }
    if (!monitorMotor(7000) || !checkSpeed(0, 0)) {
        return false;
    }
    if (statusWord & (1U << 8)) {
        Serial.println("P0680 ainda indica inversor em operação.");
        return false;
    }
    return true;
}


/**
 * Operações do inversor
 */

bool configureRamps(uint16_t value) {
    // P0100/P0101 usam resolução de 0,1 s.
    if (!drive.writeHreg(P_ACCEL, value) || !drive.writeHreg(P_DECEL, value)) {
        reportError("Escrita das rampas");
        return false;
    }
    uint16_t ramps[2];
    if (!drive.readHreg(P_ACCEL, ramps, 2)) {
        reportError("Confirmação das rampas");
        return false;
    }
    if (ramps[0] != value || ramps[1] != value) {
        Serial.println("As rampas lidas divergem do valor solicitado.");
        return false;
    }
    return true;
}

bool setMotor(uint16_t control) {
    const uint16_t command[] = {control, REF_30HZ};
    if (!drive.writeHreg(P_CONTROL, command, 2)) {
        reportError("Escrita de P0684/P0685");
        return false;
    }
    return true;
}

bool readMotorStatus() {
    uint16_t values[2];
    if (!drive.readHreg(P_STATUS, values, 2) || !drive.readHreg(P_FREQ, &frequency)) {
        reportError("Leitura da telemetria");
        return false;
    }
    statusWord = values[0];
    // P0681 usa complemento de dois. P0005 é a magnitude em 0,1 Hz.
    normalizedSpeed = values[1] >= 32768 ? static_cast<int32_t>(values[1]) - 65536 : values[1];
    Serial.printf("P0680=0x%04X | P0681=%ld | P0005=%.1f Hz\n",
                  static_cast<unsigned>(statusWord), static_cast<long>(normalizedSpeed),
                  frequency / 10.0);
    return true;
}

bool monitorMotor(uint32_t duration) {
    const uint32_t start = millis();
    while (millis() - start < duration) {
        if (!readMotorStatus()) {
            return false;
        }
        delay(POLL_MS);
    }
    return true;
}

bool checkSpeed(uint16_t expectedFrequency, int32_t expectedSpeed) {
    if (frequency == expectedFrequency && normalizedSpeed == expectedSpeed) {
        return true;
    }
    Serial.println("Telemetria diverge da condição esperada.");
    return false;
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
