# LAB04 — Modbus RTU via RS485

**Release:** v0.1.0-beta.1. **Estado:** roteiro preparado; teste físico adiado por falta de transceiver. O LAB05 pode ser executado independentemente.

## Objetivo e materiais

Repetir os ensaios do [LAB03](../03-modbus-rtu-usb/README.md) sobre uma interface RS485 half-duplex. São necessários ESP32 clássico com GPIO16/17 disponíveis, transceiver RS485 de lógica 3,3 V (por exemplo, MAX3485), adaptador USB–RS485 com direção automática no PC, cabo USB de dados para o ESP32 e ligação diferencial curta. Arduino ESP32 3.x e modbus-esp8266 4.1.0.

## Conexões

| ESP32 | Transceiver 3,3 V |
| --- | --- |
| GPIO17 TX2 | DI |
| GPIO16 RX2 | RO |
| GPIO4 | DE e /RE unidos |
| 3V3 | VCC (somente módulo compatível com 3,3 V) |
| GND | GND |

Ligue A/B do transceiver ao par diferencial do adaptador PC, conforme a identificação dos fabricantes (rótulos A/B podem ser invertidos). Utilize referência comum de sinal conforme os adaptadores e terminação apropriada ao barramento, evitando duplicar terminadores já presentes. Nunca ligue A/B a GPIOs. Módulos de 5 V não devem aplicar 5 V ao RX do ESP32.

A UART0 continua ligada ao USB da placa para gravação e Monitor Serial a 115200 baud. A UART2 é dedicada ao RTU; DE alto e /RE alto durante envio, baixos durante recepção. A biblioteca controla o GPIO4.

## Execução

1. Aplique Pronto para RTU na release; selecione a COM do adaptador USB–RS485 (não a COM do ESP32).
2. Configure endereço 1, 19200, 8E1; P0313=1 e P0314=5 s. Confira as fontes e a frequência nominal conforme LAB03.
3. Grave [esp32_rtu_rs485.ino](esp32_rtu_rs485/esp32_rtu_rs485.ino), abra o Monitor Serial a 115200 e inicie o servidor. Use gráfico de 60 s.
4. Repita E01–E05 do LAB03: FC03 P0100, FC06 rampas 5 s, FC16 P0682/P0683 [23,4096] e [19,4096], FC06 P0682=18. Esperado +30 Hz, −30 Hz e parada; monitor mostra P0680, P0681 e P0005, sem repetir o movimento.
5. Finalize parado, pare o servidor, restaure Padrão de fábrica.

## Aceitação

Tráfego válido em ambas as direções, sequência concluída, monitor serial independente, ausência de erros persistentes. Se houver falha de comunicação, confira seleção da COM, DE/RE, polaridade, alimentação, referência comum, baud/paridade e endereço. Firmware não compilado nem testado em hardware neste momento. Não conectar a uma máquina real.

## Registro

Teste físico pendente; não contabilizar como aprovado. Relatar placa, transceiver, adaptador, resultado e desvios em [Issues](https://github.com/phlangone/virtual-drive/issues).

[Voltar aos laboratórios](../README.md)
