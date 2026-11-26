# LAB06 — Modbus TCP com Wokwi

**Release:** v0.1.0-beta.1. **Estado:** roteiro preparado; compilação e comunicação ainda não verificadas no Wokwi.

## Objetivo

Repetir o LAB05 com um ESP32 simulado no navegador. O firmware mantém o protocolo Modbus TCP, as operações do CFW500 e a biblioteca modbus-esp8266 4.1.0. Não é necessário ESP32 físico.

## Restrição de acessibilidade

O gateway público gratuito do Wokwi permite conexões de saída para a internet, mas não alcança a rede local. O Private IoT Gateway, necessário para o procedimento abaixo, é um recurso de planos pagos, segundo a [documentação oficial](https://docs.wokwi.com/guides/esp32-wifi) e [planos](https://wokwi.com/pricing). A extensão VS Code também possui requisitos próprios de licenciamento. Este roteiro não constitui solução gratuita validada de acesso local.

Não exponha o Modbus TCP diretamente à internet, não encaminhe portas do roteador e não desative o firewall. A busca de alternativa gratuita e segura permanece pendente; não está incluída nesta validação.

## Arquitetura

```mermaid
flowchart LR
    E["ESP32 virtual / Wokwi-GUEST"] --> G["Private IoT Gateway"]
    G --> V["VirtualDrive / 127.0.0.1:1502"]
```

O firmware resolve host.wokwi.internal pelo DNS virtual e usa o IPv4 obtido na API ModbusIP. O serviço permanece no loopback do computador que executa o gateway.

## 1. VirtualDrive

Aplique Pronto para TCP, com motor e servidor parados. Configure Comunicação: IPv4 127.0.0.1, porta 1502, Unit ID 1. Confira P0313=1 e P0806=5 s; demais parâmetros conforme [LAB05](../05-modbus-tcp/README.md). Inicie o servidor. Use gráfico de 60 s. Não altere a rede do computador.

## 2. Gateway privado

Se tiver acesso ao recurso, baixe o gateway oficial em [wokwigw releases](https://github.com/wokwi/wokwigw/releases). Extraia e execute o binário adequado ao seu sistema; confira a origem antes de executar. O gateway deve escutar a porta local 9011.

Crie um [projeto ESP32 no Wokwi](https://wokwi.com/projects/new/esp32). Copie o conteúdo de [sketch.ino](sketch.ino), [diagram.json](diagram.json) e adicione modbus-esp8266 pelo Library Manager, com [libraries.txt](libraries.txt) fixando a versão 4.1.0. No editor, pressione F1, selecione Enable Private Wokwi IoT Gateway e confirme. Inicie a simulação; a janela do gateway deve indicar cliente conectado.

## 3. Ensaios

Observe o Monitor Serial e a Bancada. O ESP32 conecta-se ao Wi-Fi virtual Wokwi-GUEST, resolve host.wokwi.internal, conecta-se ao servidor e executa a sequência do LAB05. E01 leitura inicial; E02 rampas de 5 s; E03 +30 Hz; E04 −30 Hz; E05 parada e polling. Os endereços e valores são os mesmos do LAB05.

A simulação do ESP32 pode avançar mais lentamente que o relógio do PC. Se ocorrer timeout de watchdog, registre a velocidade da simulação, pausas, tráfego e P0806; não conclua que o transporte falhou apenas pelo alarme. O watchdog de 5 s é configuração inicial para ensaio; uma eventual alteração deve ser registrada. Não desabilite proteções em equipamentos reais.

## 4. Aceitação

Conexão TCP, leitura/escrita e sequência completa, sem erros persistentes, sem partida espontânea após finalização. Confirme o gráfico e RX/TX. Registre plano/gateway utilizado, versão da biblioteca, resultado e eventuais desvios. Não registrar como aprovado sem teste. Encerre com motor parado e servidor desligado.

## Referências

- [Wokwi — ESP32 WiFi](https://docs.wokwi.com/guides/esp32-wifi)
- [Wokwi — Arduino Libraries](https://docs.wokwi.com/guides/libraries)
- [LAB05](../05-modbus-tcp/README.md)

[Voltar aos laboratórios](../README.md)
