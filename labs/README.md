# Laboratórios do VirtualDrive

Roteiros práticos de utilização e validação do simulador. A versão de referência desta sequência é [v0.1.0-beta.1](https://github.com/phlangone/virtual-drive/releases/tag/v0.1.0-beta.1).

Utilize o executável da release, não a aplicação iniciada pelo Python. Não é necessário modificar o código do simulador para realizar os ensaios.

| Nº | Laboratório | Situação |
| --- | --- | --- |
| 01 | [Operação local](01-local-operation/README.md) | Aprovado qualitativamente pelo usuário |
| 02 | [Entradas e saídas virtuais](02-virtual-io/README.md) | Aprovado pelo usuário |
| 03 | [Modbus RTU via USB/UART](03-modbus-rtu-usb/README.md) | Aprovado; observação de falha registrada |
| 04 | [Modbus RTU via RS485](04-modbus-rtu-rs485/README.md) | Roteiro preparado; aguardando hardware |
| 05 | [Modbus TCP com ESP32 físico](05-modbus-tcp/README.md) | Aprovado pelo usuário |
| 06 | [HTTPS com ESP32 no Wokwi Web gratuito](06-wokwi/README.md) | Implementado. Ensaio experimental pendente |
| 07 | Falhas de comunicação | Planejado |

## Biblioteca dos exemplos ESP32

Adotar `modbus-esp8266` (Alexander Emelianov), versão de referência 4.1.0, nos exemplos Modbus RTU e TCP. A biblioteca é distribuída pelo Gerenciador de Bibliotecas do Arduino. O LAB06 usa VirtualDriveClient para HTTPS. O Bridge traduz as operações para Modbus TCP local.

## Método

Cada laboratório contém objetivo, pré-requisitos, configuração, procedimento, resultados esperados e critérios de aceitação. Registre os resultados observados separadamente das previsões. Não marque um ensaio como aprovado antes de executá-lo.

Ao identificar um desvio, registre versão, sistema operacional, configuração, passos para reproduzir, resultado esperado/observado e evidências no [GitHub Issues](https://github.com/phlangone/virtual-drive/issues/new/choose). Use o identificador do laboratório e do ensaio no título. Não inclua informações pessoais ou confidenciais nas capturas.

Os resultados serão consolidados para a próxima versão. Problemas impeditivos poderão justificar uma correção antecipada. O código da versão publicada permanece imutável.

Os ensaios validam um emulador educacional, não a equivalência elétrica ou a segurança de um CFW500 físico.

[Voltar ao projeto](../README.md)
