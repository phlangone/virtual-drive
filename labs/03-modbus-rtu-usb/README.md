# Laboratório 03 — Modbus RTU via USB/UART

**Versão de referência:** v0.1.0-beta.1 · **Estado:** validado pelo usuário; observação sobre falhas em investigação  
**Duração estimada:** 15–25 minutos após configuração do ambiente Arduino.

## Objetivo

Utilizar um ESP32 físico como mestre Modbus RTU e o VirtualDrive como servidor, sem módulo RS485. Validar leitura e escrita de parâmetros, palavras de controle, referência normalizada e monitoramento. O enquadramento RTU e o CRC são reais, mas o meio físico é USB/UART ponto a ponto, não RS485.

## Materiais

- PC Windows com o [VirtualDrive beta.1](https://github.com/phlangone/virtual-drive/releases/tag/v0.1.0-beta.1).
- ESP32 clássico DevKit com conversor USB/UART integrado (CP210x, CH340 ou equivalente).
- Cabo USB de dados; driver do conversor se necessário.
- Arduino IDE, pacote de placas esp32 da Espressif (família 3.x) e biblioteca [modbus-esp8266](https://github.com/emelianov/modbus-esp8266), de Alexander Emelianov, versão 4.1.0, pelo Gerenciador de Bibliotecas.

O exemplo foi escrito para a UART0 do ESP32 clássico, não para USB CDC nativo de outras variantes. Não utilize este firmware para comandar um inversor ou máquina reais. Não conecte nada aos GPIOs nem aos terminais de potência do inversor.

## Arquitetura

```mermaid
flowchart LR
    ESP["ESP32 / Mestre RTU"] <-->|UART0 TX/RX| Bridge["Conversor USB/UART da placa"]
    Bridge <-->|USB / COM| PC["VirtualDrive / Servidor RTU"]
```

O mesmo cabo é usado para gravar firmware e transmitir telegramas. A porta COM não pode ser usada simultaneamente pelo Arduino IDE (Monitor Serial) e pelo VirtualDrive. Não imprimir texto de depuração na UART0: ela transporta dados binários Modbus.

## 1. Configuração do simulador

1. Abra o executável da release, com motor e servidor parados.
2. Aplique o perfil **Pronto para RTU** em Preferências. Confirme modo REM e comandos locais desabilitados.
3. Na tela Comunicação, selecione Modbus RTU e configure:

| Campo | Valor |
| --- | --- |
| Porta serial | COM correspondente ao ESP32 |
| P0308 | 1 |
| P0310 | 19200 baud (opção 1) |
| P0311 | 8E1 (opção 1: 8 bits, paridade par, 1 stop bit) |

4. Em Parâmetros, com servidor e motor parados, ajuste P0314 para **5 s** (palavra bruta 50) e confirme P0313 = 1 (parada por rampa). O watchdog é uma proteção didática adicional; será estudado no LAB07.
5. Confira P0220 = 1, P0222 = 9, P0226 = 5, P0227 = 2, P0228 = 3, P0105 = 3, P0403 = 60 Hz e P0134 = 66 Hz. Não inicie o servidor antes de gravar o firmware.

## 2. Firmware

No Gerenciador de Bibliotecas, procure pelo nome exato `modbus-esp8266` e selecione a versão 4.1.0. Apesar do nome, a biblioteca também suporta ESP32. O exemplo usa `ModbusRTU.h`, `mb.begin(&Serial0)` e `mb.client()`. As funções `readHreg()` e `writeHreg()` iniciam transações; `mb.task()` processa a resposta e o callback informa sucesso ou erro. Para manter o roteiro sequencial e didático, o firmware aguarda cada transação antes de iniciar a seguinte. A mesma biblioteca será adotada nos próximos exemplos RTU e TCP.

Abra [esp32_rtu_usb.ino](esp32_rtu_usb/esp32_rtu_usb.ino), selecione a placa e a porta COM no Arduino IDE e compile/grave. Feche o Monitor Serial. O firmware aguarda uma resposta válida ao P0100, executa um único ciclo de movimento e passa a consultar telemetria sem repetir o ciclo. Em caso de erro durante o ensaio, tenta enviar parada e interrompe o polling.

Não há comandos de depuração pela UART0. O resultado é observado na Bancada e em Diagnóstico do VirtualDrive. A versão anterior do firmware foi validada pelo usuário. O código atual foi reorganizado em seções de configuração, aplicação principal, sequência experimental, operações do inversor e comunicação Modbus. A versão refatorada também foi validada pelo usuário. Injeção de falha durante operação parou o motor, seguida de timeout de comunicação; investigação registrada em [issue](https://github.com/phlangone/virtual-drive/issues/8).

## 3. Execução

1. Inicie o servidor RTU no VirtualDrive. Se necessário, pressione EN/RESET na placa após abrir a porta, sem pressionar BOOT.
2. Retorne rapidamente à Bancada; use uma janela de 60 s no gráfico para observar todo o ciclo de aproximadamente 30 s.
3. Em Diagnóstico, verifique tráfego RX/TX e palavras de controle e estado. O firmware repete leituras após terminar, mas não reinicia o motor.

| Etapa | FC | Endereço PDU | Dados / resultado |
| --- | --- | --- | --- |
| E01 — Leitura inicial | 03 | 100 | P0100, 1 registrador, padrão 100 = 10 s |
| E02 — Escrita | 06 | 100 e 101 | 50 = 5 s em cada rampa |
| E02 — Confirmação | 03 | 100 | 2 registradores, [50, 50] |
| E03 — Gira horário | 16 | 682 | [23, 4096], 30 Hz |
| E03 — Monitoramento | 03 | 680 e 5 | P0680/P0681 e P0005; 4096 e 300 estabilizados |
| E04 — Reversão | 16 | 682 | [19, 4096], −30 Hz |
| E04 — Monitoramento | 03 | 680 e 5 | P0681 = −4096 (bruto 61440), P0005 = 300 |
| E05 — Para | 06 | 682 | 18; desaceleração por rampa |
| E05 — Monitoramento | 03 | 680 e 5 | Frequência zero, bit 8 de P0680 desligado |

Todos os endereços são base zero; não adicionar 40001 ou 1. P0100/P0101 usam resolução de 0,1 s, P0005 de 0,1 Hz. A referência serial P0683 usa 8192 para a frequência nominal: 4096/8192 × 60 = 30 Hz. P0681 tem sinal, mas P0005 informa magnitude.

### Palavra de controle P0682

| Bit | 0 | 1 | 2 | 4 |
| --- | --- | --- | --- | --- |
| Função | Gira | Habilita geral | Sentido horário | Remoto |
| 0x0017 | 1 | 1 | 1 | 1 |
| 0x0013 | 1 | 1 | 0 | 1 |
| 0x0012 | 0 | 1 | 0 | 1 |

Demais bits ficam em zero. O perfil já seleciona REM fixo, mas o bit 4 permanece ativo para representar o comando remoto.

## 4. Critérios de aceitação

- RX e TX válidos, sem erros persistentes de comunicação.
- P0100/P0101 alterados de 10 para 5 s por FC06.
- Frequência estabiliza em +30 Hz, cruza zero na reversão e estabiliza em −30 Hz.
- Desaceleração termina em zero e não ocorre novo ciclo espontâneo.
- P0681 representa o sentido corretamente, P0005 permanece positivo durante a reversão.
- A IHM não sobrepõe o comando serial. O servidor permanece funcional ao final, respondendo ao polling.

Não confundir ausência de movimento com ausência de comunicação: confira o log de tráfego.

## 5. Solução de problemas

| Sintoma | Verificação |
| --- | --- |
| Porta ocupada | Feche Monitor Serial, Plotter Serial e outras aplicações que utilizem a COM. |
| Sem RX/TX | Verifique COM, cabo de dados, driver e firmware; confira se o conversor está ligado à UART0. |
| RX sem resposta | Confira endereço 1, 19200 baud, 8E1 e CRC; os bytes de boot do ESP32 não são telegramas Modbus válidos. |
| ESP32 reinicia ao abrir COM | Algumas placas têm circuito de auto-reset acionado por DTR/RTS; pressione EN após abrir a porta. Se persistir, registre a variante da placa e o comportamento para investigação. |
| Comunicação funciona, motor não gira | Confira perfil RTU, fontes de comando, P0682 e falhas. |
| A0128 | Verifique interrupção de polling; watchdog de 5 s pode ter atuado. |

Para repetir, primeiro assegure frequência zero, servidor ativo e ausência de falha; pressione EN na placa. Para encerrar, confirme motor parado, pare o servidor e restaure Padrão de fábrica. Não use a desconexão do cabo como único método de parada.

## 6. Registro

Preencha [registro.md](registro.md) ou informe o resultado qualitativo e eventuais problemas. Registre placa, versão do core Arduino e COM utilizada se houver divergência. Abra issues com prefixo LAB03-E01 a LAB03-E05. Não altere o executável da beta.1.

## Referências

- [Manual de integração RTU do projeto](../../docs/rtu-lab.md).
- [Especificação de parâmetros](../../docs/parameter-specification.md).
- [modbus-esp8266 4.1.0 — biblioteca Arduino](https://github.com/emelianov/modbus-esp8266/tree/4.1.0).
- Manual WEG de comunicação Modbus RTU CFW500, 10001316347/03.

[Voltar aos laboratórios](../README.md)
