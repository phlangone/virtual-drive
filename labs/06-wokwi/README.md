# LAB06 — ESP32 no Wokwi

Controle e monitore o VirtualDrive pelo ESP32 simulado, usando a biblioteca VirtualDriveClient. O exemplo configura rampas, executa giro nos dois sentidos a 30 Hz e finaliza com parada por rampa.

**Pré-requisitos:** VirtualDrive beta.2 ou posterior, internet e [Wokwi Web](https://wokwi.com/projects/new/esp32) gratuito. Não é necessário hardware, Python ou Arduino CLI.

```mermaid
flowchart LR
    E["ESP32 / Wokwi"] -->|HTTPS| T["Quick Tunnel"]
    T -->|HTTP local| B["Bridge"]
    B -->|Modbus TCP| V["VirtualDrive"]
```

## 1. Prepare o VirtualDrive

Com o motor parado, aplique **Pronto para TCP** em Preferências. Em Comunicação, configure:

| Item | Valor |
| --- | --- |
| Host / porta TCP | 127.0.0.1:1502 |
| Unit ID | 1 |
| P0403 | 60 Hz |
| P0313 | 1 — parada por rampa |
| P0806 | 20 s (ponto de partida para o Wokwi) |

Inicie o servidor. Em **Integração externa — Wokwi / IoT**, selecione **Cloudflare Quick Tunnel**, defina a duração e inicie a sessão. Copie a URL e o token quando aparecer **Túnel iniciado**.

## 2. Monte o projeto no Wokwi

Abra o [modelo ESP32](https://wokwi.com/projects/new/esp32). Substitua as abas sketch.ino e diagram.json pelos arquivos deste diretório. Adicione root_ca.h, libraries.txt e as duas fontes [VirtualDriveClient.h e VirtualDriveClient.cpp](../../libraries/VirtualDriveClient/src/) pelo menu de arquivos (**Upload file(s)...** ou **New file...**). libraries.txt instala ArduinoJson 6.21.6.

Edite as constantes do sketch:

```cpp
const char* BRIDGE_URL = "https://exemplo.trycloudflare.com/api/v1";
const char* SESSION_TOKEN = "SEU_TOKEN";
```

A URL acima é ilustrativa. Use a URL e o token da sua sessão. O Wokwi compila o projeto ao clicar em **Start Simulation**.

> **TLS:** a validação do certificado é o padrão. No Wokwi, ela apresentou falhas de handshake. Para reproduzir o ensaio educacional validado, é necessário optar por `INSECURE_TLS_FOR_WOKWI = true` se a validação falhar. A conexão fica criptografada, mas não autentica o servidor. Use apenas dados fictícios e token descartável; terceiros podem interceptá-lo. Nunca publique ou compartilhe o sketch com credenciais.

## 3. Execute e observe

Abra o Monitor Serial (115200) e o gráfico do VirtualDrive. Compare as leituras com o inversor:

| Operação | Resultado esperado |
| --- | --- |
| FC06 — P0100/P0101 = 50 | Rampas de 5 s |
| FC16 — P0684/P0685 = [23, 4096] | Giro horário, P0681 = +4096 e P0005 = 30 Hz |
| FC16 — P0684/P0685 = [19, 4096] | Giro anti-horário, P0681 = −4096 e P0005 = 30 Hz |
| FC06 — P0684 = 18 | Parada por rampa; P0681 e P0005 chegam a zero |
| FC03 — P0680/P0681 e P0005 | Monitoramento contínuo após o ciclo |

O bit 8 de P0680 indica operação/rampa ativa. Os intervalos de giro e parada usam o relógio simulado, que pode ser mais lento que o relógio do PC. Confira as grandezas após a estabilização.

## 4. Encerre

Pare a simulação, clique em **Encerrar sessão** na GUI e restaure os placeholders no sketch. Antes de reiniciar, confira se o motor está parado.

Em caso de falha, o firmware deixa de enviar requisições; uma escrita sem confirmação pode ter sido aplicada. Confira a bancada. Se o watchdog atuar durante o ciclo, verifique a lacuna real entre telegramas e ajuste P0806 somente se necessário, mantendo-o positivo. O health não rearma o watchdog.

**Mais informações:** [VirtualDriveClient](../../libraries/VirtualDriveClient/README.md) · [Bridge](../../docs/bridge/README.md) · [Diagnóstico opcional](diagnostics/README.md) · [Segurança](../../docs/bridge/security.md)
