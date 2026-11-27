# VirtualDriveClient

Biblioteca Arduino síncrona para ESP32 que converte operações de registradores em requisições à [API HTTP v1](../../docs/bridge/api-v1.md). Use Wi-Fi na aplicação e configure a URL completa do Bridge, incluindo `/api/v1`.

## Instalação

**Arduino IDE.** Instale **esp32 by Espressif Systems 3.3.13** no Gerenciador de Placas e **ArduinoJson 6.21.6** no Gerenciador de Bibliotecas. Copie esta pasta `VirtualDriveClient` inteira para `libraries` dentro do Sketchbook. Reabra a IDE, escolha **ESP32 Dev Module** e abra **Arquivo → Exemplos → VirtualDriveClient**. Os guias oficiais explicam como adicionar o [índice de placas da Espressif](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html).

**Arduino CLI 1.3.1.** Execute na raiz do repositório.

```sh
arduino-cli core update-index --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core install esp32:esp32@3.3.13 --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli lib install ArduinoJson@6.21.6
arduino-cli compile --fqbn esp32:esp32:esp32 --library libraries/VirtualDriveClient libraries/VirtualDriveClient/examples/BasicRead
arduino-cli compile --fqbn esp32:esp32:esp32 --library libraries/VirtualDriveClient libraries/VirtualDriveClient/examples/DriveCycle
```

O core fornece `WiFi`, `HTTPClient` e `WiFiClientSecure`. ArduinoJson 6.21.6 cria os JSONs das requisições e valida o conteúdo recebido. Os documentos são temporários, têm capacidade limitada e mantêm seus pools no heap. A leitura de 125 registradores continua suportada.

## Interface

```cpp
#include <VirtualDriveClient.h>

VirtualDriveClient drive;

// Após conectar o Wi-Fi e sincronizar o relógio.
// token vem do operador. rootCA contém a CA confiável em PEM.
if (drive.begin("https://bridge.example.invalid/api/v1", token, rootCA)) {
    uint16_t status[2];
    if (drive.readHreg(680, status, 2)) {
        // status[0] é P0680. status[1] é P0681 em formato bruto.
    }
}
```

| Método | Comportamento |
| --- | --- |
| `begin(baseUrl, token, rootCA = nullptr)` | Configura DNS ou IPv4, porta opcional, caminho `/api/v1` e token. Não abre conexão. A biblioteca copia o token. Mantenha o PEM vivo até `end()` ou outro `begin()`. |
| `readHreg(address, values, count = 1)` | FC03, endereços PDU 0–849 e 1–125 valores. Em falha, preserva o buffer de saída. |
| `writeHreg(address, value)` | FC06, um valor bruto de 16 bits. |
| `writeHreg(address, values, count)` | FC16, 1–123 valores contíguos em um único POST. O Bridge decide se todos os endereços estão autorizados. |
| `health()` e `modbusState()` | Consulta e fornece o último estado retornado com sucesso (`Unknown`, `Connected` ou `Disconnected`). O health não gera telegrama Modbus nem alimenta o watchdog. |
| `lastError()` | Devolve uma cópia do diagnóstico da última tentativa. `kind` classifica o erro local, `httpStatus` é zero na ausência de um status, `bridgeCode` aponta para um código estático ou é nulo, e `modbusException` é zero na ausência de exceção. `httpClientError` e `tlsError` preservam os códigos nativos negativos quando disponíveis. `durationMs` mede a operação pelo relógio local e `reusedConnection` indica tentativa de envio no socket anterior. `chunkedResponse` identifica o framing da resposta. `writeOutcomeUnknown` sinaliza escrita potencialmente aplicada. |
| `allowHttpForDevelopment()` | Habilita HTTP em texto claro até `end()`, para teste em ambiente isolado. |
| `allowInsecureTlsForDevelopment()` | Permite HTTPS sem identidade autenticada se `begin()` for chamado sem CA. Uma CA explícita sempre habilita validação. Use somente no simulador educacional com dados fictícios e token descartável. |
| `end()` | Fecha a conexão, descarta a sessão e limpa os opt-ins. Não envia comando ao motor. |

Leituras e escritas usam endereços base zero. O buffer deve comportar `count` valores. Para P0681, converta o valor bruto acima de 32767 subtraindo 65536 em um tipo com sinal de pelo menos 32 bits. Um ACK de escrita confirma os registradores, e o movimento deve ser conferido pela telemetria.

## Erros e limites de transporte

- `Network` indica falha de rede, de TLS ou de envio. `Timeout` indica expiração detectada pelo cliente. `InvalidResponse` indica HTTP ou JSON inesperado, truncado ou fora do limite. O status HTTP fica disponível quando foi possível lê-lo.
- `Http` indica um erro do contrato com envelope válido. HTTP 401 requer conferir o token. HTTP 422 com `modbusException` registra rejeição pelo inversor. Em 429, aguarde antes de iniciar uma nova consulta. Uma escrita incerta exige conferir registradores e telemetria antes de decidir se deve emitir outro comando.
- Resposta JSON com `Content-Length` ou `Transfer-Encoding: chunked` em HTTP/1.1. `HTTPClient::writeToStream()` decodifica os chunks e entrega o corpo a um buffer de até 1 KiB. O cliente limita o total lido no socket a 3 KiB, solicita `Accept-Encoding: identity` e rejeita compressão, redirecionamentos e comprimentos ambíguos. A sintaxe de framing, incluindo extensões e trailers de chunks, segue o parser do SDK. A sintaxe JSON segue o ArduinoJson, com verificação do contrato e rejeição de conteúdo após o objeto.
- O cliente pede 10 s para conexão TCP e 60 s para negociação TLS. A recepção tem prazo de 30 s após o envio. DNS e escrita no socket seguem os limites do core. No Wokwi, esses prazos usam o relógio da simulação.
- A sessão mantém uma instância de `HTTPClient` e do cliente de rede. Com `Content-Length` e keep-alive aceito pelo servidor, operações sucessivas podem usar a mesma conexão. Respostas chunked são aceitas, mas a conexão fecha por causa dos trailers que o SDK pode deixar no socket. Se o servidor fechar a conexão, a próxima chamada pode abrir outra. Uma falha de escrita nunca dispara uma segunda requisição. [ReuseConnection](https://github.com/espressif/arduino-esp32/blob/3.3.13/libraries/HTTPClient/examples/ReuseConnection/ReuseConnection.ino) · [BasicHttpsClient](https://github.com/espressif/arduino-esp32/blob/3.3.13/libraries/HTTPClient/examples/BasicHttpsClient/BasicHttpsClient.ino)
- No modo padrão, forneça a CA confiável, use o hostname do certificado e sincronize o relógio. O modo educacional sem validação permite falsificação do servidor e interceptação do token. Ele exige opt-in explícito e não é acionado por falhas TLS.

## Exemplos e validação

- **BasicRead** lê P0005 a cada segundo e para o polling se houver erro.
- **DriveCycle** confirma P0100/P0101, executa giro direto e reverso a 30 Hz, para por rampa e monitora P0680/P0681/P0005. Cada partida envia um único FC16. O ciclo roda uma vez por inicialização. Em erro, interrompe as requisições sem repetir comandos. Se o motor já estiver em movimento, a reação à perda de comunicação segue o watchdog parametrizado no VirtualDrive.

A compilação pode ser conferida com os comandos acima. O [workflow Arduino client](../../.github/workflows/arduino-client.yml) também compila os exemplos e roda os testes de host com o `HTTPClient` real do core ligado a um socket simulado, com sanitizadores de memória. O teste inspeciona o hostname e a CA usados na configuração. A negociação TLS real e a medição de heap e stack no ESP32 simulado ficam no [backlog experimental](../../docs/bridge/backlog.md).

Os sketches usam endereços fictícios. Em uma futura bancada autorizada, ajuste `BRIDGE_URL`, o PEM em `ROOT_CA` e `NTP_SERVER`. Grave o sketch, abra o Monitor Serial a 115200, selecione nova linha e informe rede, senha e token pelos prompts. As credenciais não são embutidas no firmware. Use a porta serial local, sem salvar ou compartilhar seu histórico.

O Bridge da 08.1 escuta no loopback do PC, que o ESP32 não alcança diretamente. O teste físico com a beta.1 fica pendente até haver conectividade aprovada que preserve esse bind. O [roteiro da 08.1](../../docs/bridge/local-validation.md) continua aplicável no próprio PC.
