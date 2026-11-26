# LAB05 — Modbus TCP com ESP32 físico

**Release:** v0.1.0-beta.1. **Estado:** execução física confirmada pelo usuário.

## Objetivo

Executar o mesmo ciclo do LAB03 por Wi-Fi e Modbus TCP, mantendo a UART0 para depuração. Não requer transceiver nem conversor externo. ESP32 clássico, cabo USB de dados, PC Windows, rede Wi-Fi de 2,4 GHz acessível ao ESP32, Arduino ESP32 3.x e modbus-esp8266 4.1.0.

## Arquitetura

```mermaid
flowchart LR
    E["ESP32 / cliente Modbus TCP"] <-->|Wi-Fi| R["Rede local"]
    R <-->|TCP 1502| P["VirtualDrive / servidor"]
    E -->|USB / UART0| S["Monitor Serial"]
```

## 1. VirtualDrive

1. Execute a beta.1. Com motor e servidor parados, aplique Pronto para TCP em Preferências.
2. No Windows, execute `ipconfig` e identifique o IPv4 da interface conectada à mesma rede do ESP32.
3. Na tela Comunicação, selecione Modbus TCP; informe esse IPv4 (não 127.0.0.1), porta 1502 e Unit ID 1. Confirme a exposição na rede local quando solicitada. A porta 1502 foi escolhida para evitar conflito com a porta padrão 502.
4. Em Parâmetros, confira P0220=1, P0222=11, P0226=9, P0227=4, P0228=5, P0105=5, P0403=60 Hz e P0134=66 Hz. Configure P0313=1 e P0806=5 s (watchdog TCP).
5. Inicie o servidor. Se necessário, permita somente TCP 1502 no firewall para a rede privada/local confiável; não desligue o firewall nem encaminhe a porta à internet. Modbus TCP não oferece autenticação neste simulador.

## 2. ESP32

Abra [esp32_modbus_tcp.ino](esp32_modbus_tcp/esp32_modbus_tcp.ino) e altere WIFI_SSID, WIFI_PASSWORD e serverIP. Mantenha SERVER_PORT=1502 e UNIT_ID=1. Não publique credenciais no GitHub. Compile e grave, abra o Monitor Serial a 115200. O ESP32 espera o Wi-Fi e a conexão TCP, depois executa um ciclo único.

A biblioteca usa ModbusIP, mb.connect(), mb.isConnected(), mb.isTransaction() e mb.task(). O Unit ID é passado explicitamente em cada requisição. O exemplo mantém a organização didática aprovada no LAB03; não há reconexão que provoque nova partida automática.

## 3. Ensaios

Use gráfico de 60 s e Diagnóstico. As rampas, referência normalizada e telemetria são iguais ao LAB03, mas os registradores de escrita são específicos da Ethernet.

| Ensaio | Função | Endereço | Resultado esperado |
| --- | --- | --- | --- |
| E01 | FC03 | 100 | Leitura P0100 |
| E02 | FC06 e FC03 | 100,101 | 50,50 = rampas 5 s |
| E03 | FC16 | 684 | [23,4096], giro +30 Hz |
| E04 | FC16 | 684 | [19,4096], giro −30 Hz |
| E05 | FC06 | 684 | 18, parada por rampa |

P0685 recebe referência; P0680/P0681 e P0005 permanecem de leitura: +4096/−4096 e 300 nos dois sentidos, zero ao final. O Monitor Serial mostra IP e grandezas monitoradas, inclusive erros Modbus. Após a sequência, apenas polling; em caso de erro, tenta parada e interrompe polling, como no LAB03. O watchdog pode atuar se cessarem as leituras; investigação da issue #8 fica para LAB07.

## 4. Aceitação e diagnóstico

Servidor indica cliente conectado; RX/TX e valores coerentes, ciclo +30 → −30 → 0 Hz e nenhuma partida espontânea. Se conectar ao Wi-Fi mas não ao servidor, confira IPv4/porta, firewall, isolamento de clientes do ponto de acesso e se a interface do PC está na mesma rede. Se TCP conectar mas Modbus não responder, confira Unit ID e Diagnóstico. Finalize parado, pare o servidor e restaure o perfil de fábrica.

O firmware foi adaptado a partir da versão RTU aprovada, com API TCP conferida no código da biblioteca 4.1.0; compilação e execução confirmadas qualitativamente pelo usuário, sem desvios relatados. Não utilizar para comandar máquina real.

## Registro

Versão, placa, IP/porta (não registrar senha), resultado E01–E05, desvios e evidências. Aprovação qualitativa confirmada; medições individuais não fornecidas. Reporte problemas em [Issues](https://github.com/phlangone/virtual-drive/issues).

[Voltar aos laboratórios](../README.md)
