#include <Arduino.h>
#include <WiFi.h>
#include <ModbusIP_ESP8266.h>

/**
 * Configurações
 */

// Rede virtual do Wokwi e nome do computador no gateway privado.
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";
const char* SERVER_HOST = "host.wokwi.internal";
IPAddress serverIP;
constexpr uint16_t SERVER_PORT = 1502;
constexpr uint8_t UNIT_ID = 1;

// Endereços dos registradores do CFW500
constexpr uint16_t P_FREQ    = 5;
constexpr uint16_t P_ACCEL   = 100;
constexpr uint16_t P_DECEL   = 101;
constexpr uint16_t P_STATUS  = 680;
constexpr uint16_t P_CONTROL = 684;

// Palavras de comando do inversor (P0684)
constexpr uint16_t RUN_FORWARD = 0x0017;
constexpr uint16_t RUN_REVERSE = 0x0013;
constexpr uint16_t STOP        = 0x0012;

// Referência normalizada (P0685)
// 8192 corresponde à frequência nominal de 60 Hz
constexpr uint16_t REF_30HZ = 4096;

ModbusIP mb;

// Estado da aplicação e das transações Modbus
bool responseOk   = false;
bool experimentOk = false;

// Grandezas monitoradas
uint16_t statusWord = 0;
uint16_t frequency  = 0;  // Resolução de 0,1 Hz
int16_t normalizedSpeed = 0;


/**
 * Aplicação principal
 */

void setup() {
    Serial.begin(115200);
    connectWiFi();
    mb.client();

    // Aguarda a disponibilidade do VirtualDrive
    Serial.println("Aguardando VirtualDrive...");
    waitForServer();

    // Executa um único ciclo de operação
    experimentOk = runExperiment();
    Serial.println(experimentOk ? "Ensaio concluido" : "Ensaio interrompido");

    if (!experimentOk) {
        stopMotor();
    }
}

void loop() {
    // Após o experimento, mantém apenas o monitoramento.
    // Em caso de falha, interrompe as requisições.
    if (experimentOk) {
        experimentOk = readMotorStatus();
    }

    mb.task();
    delay(500);
}


/**
 * Sequência experimental
 *
 * Configura o inversor, executa movimentos nos dois
 * sentidos e finaliza com uma parada por rampa.
 */

bool runExperiment() {

    // Configura aceleração e desaceleração em 5 segundos
    if (!configureRamps(50, 50))
        return false;

    // Etapa 1: giro no sentido horário a 30 Hz
    if (!setMotor(RUN_FORWARD, REF_30HZ))
        return false;

    if (!monitorMotor(10000))
        return false;

    if (!checkSpeed(300, 4096))
        return false;

    // Etapa 2: giro no sentido anti-horário a 30 Hz
    if (!setMotor(RUN_REVERSE, REF_30HZ))
        return false;

    if (!monitorMotor(12000))
        return false;

    if (!checkSpeed(300, -4096))
        return false;

    // Etapa 3: parada por rampa
    if (!stopMotor())
        return false;

    if (!monitorMotor(7000))
        return false;

    // Confirma velocidade zero e inversor fora de operação
    return checkSpeed(0, 0)
        && !(statusWord & (1U << 8));
}


/**
 * Operações do inversor
 */

// Conecta o ESP32 à rede local.
void connectWiFi() {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD, 6);
    Serial.print("Conectando ao Wi-Fi");
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println();
    Serial.print("IP do ESP32: ");
    Serial.println(WiFi.localIP());

    // O gateway privado resolve o nome para alcançar o computador local.
    while (!WiFi.hostByName(SERVER_HOST, serverIP)) {
        Serial.println("Gateway privado indisponivel; confira a configuracao.");
        delay(2000);
    }
    Serial.print("Servidor Modbus: ");
    Serial.println(serverIP);
}

// Aguarda uma conexão TCP e uma resposta Modbus válida.
void waitForServer() {
    uint16_t value;
    while (true) {
        mb.task();
        if (!mb.isConnected(serverIP)) {
            mb.connect(serverIP, SERVER_PORT);
        }
        if (mb.isConnected(serverIP) && readRegister(P_ACCEL, &value, 1)) {
            Serial.println("VirtualDrive conectado");
            return;
        }
        delay(500);
    }
}

// Configura os tempos de rampa e confirma os valores escritos.
// Os parâmetros P0100 e P0101 possuem resolução de 0,1 s.
bool configureRamps(uint16_t acceleration,
                    uint16_t deceleration) {

    if (!writeRegister(P_ACCEL, acceleration))
        return false;

    if (!writeRegister(P_DECEL, deceleration))
        return false;

    // Leitura dos dois registradores consecutivos
    uint16_t values[2];

    if (!readRegister(P_ACCEL, values, 2))
        return false;

    return values[0] == acceleration
        && values[1] == deceleration;
}

// Envia a palavra de controle (P0684) e a referência
// de velocidade (P0685) em uma única transação.
bool setMotor(uint16_t control, uint16_t reference) {
    uint16_t values[] = {control, reference};

    return writeRegisters(P_CONTROL, values, 2);
}

// Solicita parada por rampa, mantendo a habilitação geral
bool stopMotor() {
    return writeRegister(P_CONTROL, STOP);
}

// Atualiza as grandezas de monitoramento do inversor
bool readMotorStatus() {
    uint16_t values[2];

    // Lê P0680 e P0681 em uma única requisição
    if (!readRegister(P_STATUS, values, 2))
        return false;

    statusWord = values[0];

    // P0681 representa a velocidade normalizada com sinal.
    // Valores negativos indicam sentido anti-horário.
    normalizedSpeed = static_cast<int16_t>(values[1]);

    // P0005 representa a magnitude da frequência de saída
    if (!readRegister(P_FREQ, &frequency, 1))
        return false;

    Serial.printf("P0680=0x%04X | P0681=%d | P0005=%.1f Hz\n", statusWord, normalizedSpeed, frequency / 10.0);
    return true;
}

// Monitora o inversor durante um determinado intervalo,
// realizando leituras periódicas de seus registradores.
bool monitorMotor(uint32_t duration) {
    uint32_t start = millis();

    while (millis() - start < duration) {

        if (!readMotorStatus())
            return false;

        delay(250);
    }

    return true;
}

// Verifica se o motor atingiu a condição esperada
bool checkSpeed(uint16_t expectedFrequency,
                int16_t expectedSpeed) {

    return frequency == expectedFrequency
        && normalizedSpeed == expectedSpeed;
}


/**
 * Comunicação Modbus
 *
 * A biblioteca modbus-esp8266 opera de forma assíncrona.
 * As funções abaixo abstraem esse comportamento para
 * permitir a execução sequencial das transações.
 */

// Callback executado ao finalizar uma transação Modbus.
// Indica se a operação foi concluída com sucesso.
bool onResponse(Modbus::ResultCode result,
                uint16_t transactionId,
                void* data) {

    responseOk = (result == Modbus::EX_SUCCESS);
    if (!responseOk) {
        Serial.printf("Erro Modbus: 0x%02X\n", static_cast<unsigned>(result));
    }

    return true;
}

// Aguarda a conclusão de uma transação.
// mb.task() processa a comunicação e verifica o timeout.
bool waitResponse(uint16_t transaction) {
    if (!transaction)
        return false;

    while (mb.isTransaction(transaction)) {
        mb.task();
        delay(1);
    }

    // Intervalo adicional entre requisições
    delay(10);

    return responseOk;
}

// FC03 - Read Holding Registers
bool readRegister(uint16_t address,
                  uint16_t* values,
                  uint16_t count) {

    responseOk = false;

    return waitResponse(
        mb.readHreg(serverIP, address, values,
                    count, onResponse, UNIT_ID)
    );
}

// FC06 - Write Single Register
bool writeRegister(uint16_t address, uint16_t value) {
    responseOk = false;

    return waitResponse(
        mb.writeHreg(serverIP, address, value, onResponse, UNIT_ID)
    );
}

// FC16 - Write Multiple Registers
bool writeRegisters(uint16_t address,
                    uint16_t* values,
                    uint16_t count) {

    responseOk = false;

    return waitResponse(
        mb.writeHreg(serverIP, address, values,
                     count, onResponse, UNIT_ID)
    );
}
