#include <Arduino.h>
#include <ModbusRTU.h>

// ESP32 clássico: UART0 ligada ao conversor USB/UART integrado.
// Uso exclusivo com o simulador. Não utilizar Serial.print() nesta UART.
constexpr uint8_t UNIT_ID = 1;
constexpr uint32_t BAUD = 19200;
constexpr uint16_t P_FREQ = 5;
constexpr uint16_t P_ACCEL = 100;
constexpr uint16_t P_DECEL = 101;
constexpr uint16_t P_STATUS = 680;
constexpr uint16_t P_CONTROL = 682;
constexpr uint16_t REF_30HZ = 4096;
constexpr uint16_t RUN_FORWARD = 0x0017;
constexpr uint16_t RUN_REVERSE = 0x0013;
constexpr uint16_t STOP = 0x0012;

ModbusRTU mb;

// Diagnóstico interno, sem impressão na UART0.
bool responseReceived = false;
uint8_t lastError = 0;
uint16_t statusWord = 0;
uint16_t rawFrequency = 0;
int16_t normalizedSpeed = 0;
bool completed = false;
bool failed = false;

// A biblioteca informa o resultado final por callback, inclusive timeout.
bool onResponse(Modbus::ResultCode result, uint16_t transactionId, void* data) {
  (void)transactionId;
  (void)data;
  lastError = static_cast<uint8_t>(result);
  responseReceived = true;
  return true;
}

// Neste laboratório, aguardamos cada resposta antes da próxima requisição.
// O buffer de leitura permanece válido até a transação terminar.
bool waitResponse(uint16_t accepted) {
  if (!accepted) return false;
  while (mb.server()) {
    mb.task();
    delay(1);
  }
  delay(10);
  return responseReceived && lastError == Modbus::EX_SUCCESS;
}

bool readRegisters(uint16_t address, uint16_t* values, uint16_t count) {
  responseReceived = false;
  return waitResponse(mb.readHreg(UNIT_ID, address, values, count, onResponse));
}

bool writeRegister(uint16_t address, uint16_t value) {
  responseReceived = false;
  return waitResponse(mb.writeHreg(UNIT_ID, address, value, onResponse));
}

bool command(uint16_t control, uint16_t reference) {
  uint16_t values[] = {control, reference};
  responseReceived = false;
  return waitResponse(mb.writeHreg(UNIT_ID, P_CONTROL, values, 2, onResponse));
}

bool monitorDrive() {
  uint16_t values[2] = {};
  if (!readRegisters(P_STATUS, values, 2)) return false;
  statusWord = values[0];

  // P0681: palavra com sinal em complemento de dois.
  normalizedSpeed = static_cast<int16_t>(
      values[1] < 32768U ? static_cast<int32_t>(values[1])
                         : static_cast<int32_t>(values[1]) - 65536L);

  return readRegisters(P_FREQ, &rawFrequency, 1);
}

bool monitorFor(uint32_t durationMs) {
  uint32_t start = millis();
  do {
    if (!monitorDrive()) return false;
    delay(250);
  } while (millis() - start < durationMs);
  return true;
}

bool runExperiment() {
  uint16_t ramps[2] = {};

  // Aguarda o servidor sem emitir comandos de movimento.
  while (!readRegisters(P_ACCEL, ramps, 1)) delay(500);

  // FC06: escreve os tempos de rampa em décimos de segundo.
  if (!writeRegister(P_ACCEL, 50) || !writeRegister(P_DECEL, 50)) return false;

  // FC03: confirma os dois parâmetros escritos.
  if (!readRegisters(P_ACCEL, ramps, 2)) return false;
  if (ramps[0] != 50 || ramps[1] != 50) return false;

  // FC16: palavra de controle e referência na mesma transação.
  if (!command(RUN_FORWARD, REF_30HZ)) return false;
  if (!monitorFor(10000)) return false;
  if (rawFrequency != 300 || normalizedSpeed != 4096) return false;

  // Inverte o sentido pelo bit 2, mantendo a referência positiva.
  if (!command(RUN_REVERSE, REF_30HZ)) return false;
  if (!monitorFor(12000)) return false;
  if (rawFrequency != 300 || normalizedSpeed != -4096) return false;

  // FC06: parada por rampa, mantendo a habilitação geral.
  if (!writeRegister(P_CONTROL, STOP)) return false;
  if (!monitorFor(7000)) return false;
  return rawFrequency == 0 && normalizedSpeed == 0
      && (statusWord & (1U << 8)) == 0;
}

void setup() {
  Serial0.begin(BAUD, SERIAL_8E1);
  mb.begin(&Serial0);
  mb.client();
  delay(1500);

  completed = runExperiment();
  if (!completed) {
    failed = true;
    // Tenta parar e preserva o código de erro original.
    // Se a comunicação estiver perdida, o watchdog do roteiro pode atuar.
    uint8_t originalError = lastError;
    writeRegister(P_CONTROL, STOP);
    lastError = originalError;
  }
}

void loop() {
  // Um único ciclo de movimento por reset; depois, apenas monitoramento.
  // Não repete partida após erro nem mantém o watchdog com falha de comunicação.
  if (completed && !failed) {
    if (!monitorDrive()) failed = true;
  }
  delay(500);
}
