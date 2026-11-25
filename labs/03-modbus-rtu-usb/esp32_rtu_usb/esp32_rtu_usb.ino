#include <Arduino.h>
#include <ModbusMaster.h>

// ESP32 clássico com conversor USB/UART integrado à placa.
// A UART0 é dedicada ao Modbus: não utilizar Serial.print().
constexpr uint8_t ENDERECO = 1;
constexpr uint32_t BAUD = 19200;
constexpr uint16_t P_FREQ = 5;
constexpr uint16_t P_ACEL = 100;
constexpr uint16_t P_DESACEL = 101;
constexpr uint16_t P_ESTADO = 680;
constexpr uint16_t P_CONTROLE = 682;
constexpr uint16_t REF_30HZ = 4096;
constexpr uint16_t GIRA_HORARIO = 0x0017;
constexpr uint16_t GIRA_ANTI_HORARIO = 0x0013;
constexpr uint16_t PARA = 0x0012;

ModbusMaster inversor;

// Variáveis de diagnóstico; não são transmitidas pela UART.
uint8_t ultimoErro = 0;
uint16_t estado = 0;
uint16_t frequenciaBruta = 0;
int16_t velocidadeNormalizada = 0;
bool concluido = false;
bool falhou = false;

bool ler(uint16_t endereco, uint16_t quantidade) {
  ultimoErro = inversor.readHoldingRegisters(endereco, quantidade);
  delay(10);
  return ultimoErro == ModbusMaster::ku8MBSuccess;
}

bool escrever(uint16_t endereco, uint16_t valor) {
  ultimoErro = inversor.writeSingleRegister(endereco, valor);
  delay(10);
  return ultimoErro == ModbusMaster::ku8MBSuccess;
}

bool comando(uint16_t controle, uint16_t referencia) {
  inversor.setTransmitBuffer(0, controle);
  inversor.setTransmitBuffer(1, referencia);
  ultimoErro = inversor.writeMultipleRegisters(P_CONTROLE, 2);
  delay(10);
  return ultimoErro == ModbusMaster::ku8MBSuccess;
}

bool monitorar() {
  if (!ler(P_ESTADO, 2)) return false;
  estado = inversor.getResponseBuffer(0);
  // Decodifica a palavra de 16 bits em complemento de dois.
  uint16_t bruto = inversor.getResponseBuffer(1);
  velocidadeNormalizada = static_cast<int16_t>(
      bruto < 32768U ? static_cast<int32_t>(bruto)
                    : static_cast<int32_t>(bruto) - 65536L);
  if (!ler(P_FREQ, 1)) return false;
  frequenciaBruta = inversor.getResponseBuffer(0);
  return true;
}

bool acompanhar(uint32_t duracaoMs) {
  uint32_t inicio = millis();
  do {
    if (!monitorar()) return false;
    delay(250);
  } while (millis() - inicio < duracaoMs);
  return true;
}

bool executarEnsaio() {
  // Aguarda conexão antes de emitir comandos de movimento.
  // Este exemplo é exclusivo para o simulador, não para uma máquina real.
  while (!ler(P_ACEL, 1)) delay(500);

  // FC06: tempos em décimos de segundo.
  if (!escrever(P_ACEL, 50) || !escrever(P_DESACEL, 50)) return false;
  if (!ler(P_ACEL, 2)) return false;
  if (inversor.getResponseBuffer(0) != 50 ||
      inversor.getResponseBuffer(1) != 50) return false;

  // FC16: palavra de controle e referência, na mesma transação.
  if (!comando(GIRA_HORARIO, REF_30HZ)) return false;
  if (!acompanhar(10000)) return false;
  if (frequenciaBruta != 300 || velocidadeNormalizada != 4096) return false;

  // Altera o bit de sentido, preservando a referência positiva.
  if (!comando(GIRA_ANTI_HORARIO, REF_30HZ)) return false;
  if (!acompanhar(12000)) return false;
  if (frequenciaBruta != 300 || velocidadeNormalizada != -4096) return false;

  // FC06: parada por rampa, sem retirar habilitação geral.
  if (!escrever(P_CONTROLE, PARA)) return false;
  if (!acompanhar(7000)) return false;
  return frequenciaBruta == 0 && velocidadeNormalizada == 0
      && (estado & (1U << 8)) == 0;
}

void setup() {
  Serial0.begin(BAUD, SERIAL_8E1);
  inversor.begin(ENDERECO, Serial0);
  delay(1500);  // Aguarda a estabilização da UART após a inicialização.
  concluido = executarEnsaio();
  if (!concluido) {
    falhou = true;
    // Uma tentativa de parada; se a comunicação falhar, o watchdog
    // do simulador, configurado no roteiro, também pode atuar.
    uint8_t erroOriginal = ultimoErro;
    escrever(P_CONTROLE, PARA);
    ultimoErro = erroOriginal;
  }
}

void loop() {
  // Um único ciclo de movimento por reset. Depois, somente leitura.
  // Em caso de falha, não reiniciar automaticamente nem manter o watchdog.
  if (concluido && !falhou) {
    if (!monitorar()) falhou = true;
  }
  delay(500);
}
