# Laboratórios do VirtualDrive

Atividades práticas de automação industrial e sistemas embarcados. Utilize uma [release](https://github.com/phlangone/virtual-drive/releases) compatível; o LAB06 pela GUI requer beta.2 ou posterior.

| Laboratório | O que aprender |
| --- | --- |
| [01 — Operação local](01-local-operation/README.md) | IHM, rampas, telemetria e falhas |
| [02 — I/O virtual](02-virtual-io/README.md) | Entradas e saídas digitais e analógicas |
| [03 — RTU via USB/UART](03-modbus-rtu-usb/README.md) | Endereçamento, serial e registradores |
| [04 — RTU via RS485](04-modbus-rtu-rs485/README.md) | Barramento físico (ensaio de hardware pendente) |
| [05 — Modbus TCP](05-modbus-tcp/README.md) | Comunicação por Wi-Fi com ESP32 físico |
| [06 — Wokwi](06-wokwi/README.md) | Integração HTTPS, Bridge e ESP32 simulado |

Os exemplos RTU/TCP usam modbus-esp8266 4.1.0. O LAB06 utiliza [VirtualDriveClient](../libraries/VirtualDriveClient/README.md). Cada atividade apresenta configuração, procedimento e resultados esperados.

Se houver divergências, informe versão, hardware, configuração e passos em [Issues](https://github.com/phlangone/virtual-drive/issues/new/choose), sem divulgar credenciais. Os ensaios são educacionais e não validam equivalência ou segurança de um inversor físico.
