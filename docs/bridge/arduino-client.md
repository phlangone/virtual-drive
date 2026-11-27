# Etapa 08.2 — Biblioteca Arduino VirtualDriveClient

**Estado:** compilação local aprovada pelo usuário em 27/11/2026; CI aprovado no commit `6ff10d8`. Ensaio de comunicação física/HTTPS e Wokwi pendentes.  
**Branch:** `feature/wokwi-bridge`.  
**Base:** contrato [API HTTP v1](api-v1.md), implementação da Etapa 08.1 e [LAB05](../../labs/05-modbus-tcp/README.md).

## Objetivo e escopo

Implementar uma biblioteca Arduino C++ independente, inicialmente para ESP32 (Arduino core 3.x), que converte operações de registradores em chamadas HTTP ao Bridge. Preservar endereços PDU, valores brutos e semântica de FC03, FC06 e FC16. Não é uma implementação Modbus TCP no ESP32. O Bridge continua sendo o cliente Modbus.

Validar primeiro com ESP32 físico, na rede local, somente mediante um mecanismo de teste explicitamente seguro que não altere o bind loopback de produção; alternativamente usar testes de transporte simulado no host e compilação ESP32, deixando o teste ponta a ponta para 08.5. Não expor o Bridge, abrir firewall, trocar o bind ou iniciar túnel. Não alegar que o ESP32 físico pode acessar 127.0.0.1 do PC diretamente.

## Interface proposta

```cpp
#include <VirtualDriveClient.h>

VirtualDriveClient drive;

// Após conexão Wi-Fi:
// drive.begin(baseUrl, sessionToken, rootCA);
// uint16_t values[2];
// drive.readHreg(680, values, 2);
// drive.writeHreg(100, 50);
// uint16_t command[] = {0x0017, 4096};
// drive.writeHreg(684, command, 2);
```

API síncrona, deliberadamente semelhante aos nomes usados pela modbus-esp8266 (não substituição binária nem compatibilidade integral). Proposta de assinaturas:

- `bool begin(const char* baseUrl, const char* token, const char* rootCA = nullptr)`: configura, não escreve nem inicia movimento; baseUrl inclui /api/v1.
- `bool readHreg(uint16_t address, uint16_t* values, uint16_t count = 1)`
- `bool writeHreg(uint16_t address, uint16_t value)`
- `bool writeHreg(uint16_t address, const uint16_t* values, uint16_t count)`
- `bool health()`: valida resposta HTTP, distingue estado Modbus desconhecido/conectado/desconectado; não alimenta watchdog.
- Acesso simples ao último erro, status HTTP, código de exceção Modbus se presente, indicador de resultado desconhecido da escrita e estado observado por health. Documentar tipos e vida útil dos dados retornados.
- `end()`: encerra recursos e descarta credenciais; não envia comando de movimento.

Permitir pequenos ajustes de assinatura se justificados, mantendo a experiência de uso. Sem callbacks, threads, filas ou dependência de Modbus no ESP32. Wi-Fi é responsabilidade da aplicação.

## Contrato e robustez

Consumir o contrato HTTP implementado, incluindo o envelope error e error.write_outcome. Usar Authorization Bearer, Content-Type application/json; não colocar token na URL, logs ou exemplos versionados. Desabilitar redirecionamentos. O HTTPS padrão valida certificado e hostname com CA confiável e relógio válido. A revisão 08.5.2 acrescenta um opt-in separado para HTTPS sem verificação de identidade, exclusivo do simulador educacional. HTTP sem TLS somente em modo de desenvolvimento explicitamente opt-in e em ambiente isolado, sem exposição externa; falhar fechado por padrão. Não hardcode certificado de folha ou URL de túnel. Validar entradas locais (ponteiro, quantidade, overflow, valores e limites do contrato). O Bridge continua autoridade final das permissões e escopo. Preservar FC16 como uma única requisição.

Validar status HTTP, JSON, ok, endereço e comprimento/tipo/intervalo dos valores; não modificar buffer de leitura em falha. Validar confirmação de escrita e preservar distinção entre rejeição conhecida e resultado desconhecido; falha de transporte ou resposta inválida após tentativa de escrita deve ser tratada conservadoramente como potencialmente aplicada. Não repetir escritas automaticamente, nem reconectar com partida automática. Limitar tamanho de resposta e prazos, considerando orçamento do Bridge de 7,25 s; evitar alocação sem limites. Não usar health como confirmação de conectividade Modbus atual. Documentar falhas de rede, HTTP, parsing, exceção Modbus e 429. Sem armazenamento persistente de credenciais.

## Dependências e estrutura

Preferir WiFi, HTTPClient e WiFiClientSecure do Arduino ESP32; ArduinoJson com versão explícita e justificada, se necessário. Evitar frameworks extras. Estrutura de biblioteca Arduino convencional:

```text
libraries/VirtualDriveClient/
  library.properties
  src/VirtualDriveClient.h
  src/VirtualDriveClient.cpp
  examples/BasicRead/BasicRead.ino
  examples/DriveCycle/DriveCycle.ino
  README.md
docs/bridge/arduino-client.md
```

Metadados Arduino adequados; não publicar a biblioteca nesta etapa. Exemplos com configuração fictícia e seções delimitadas por /** ... */, aplicação principal antes dos auxiliares, comentários PT-BR e identificadores ingleses. BasicRead só lê; DriveCycle replica LAB05 com confirmação de rampas, giro direto, reversão, parada e monitoramento, sem reexecutar após erro. Tratar falhas explicitamente, sem depender de impressão de token. Documentar como instalar localmente (Arduino IDE/CLI) e avaliar, sem implementar LAB06 ainda, a distribuição para Wokwi gratuito; não assumir que upload de biblioteca privada é gratuito.

## Testes e aceitação

Compilar biblioteca e exemplos para ESP32 clássico com Arduino core 3.x e versões registradas. Adicionar testes automatizados de serialização/parsing e erros usando transporte simulado ou testes equivalentes justificáveis: FC03/06/16, buffers intactos em falha, respostas truncadas/inválidas, autenticação, 422 com exceção Modbus, 429, timeouts e escrita ambígua sem repetição, limites e TLS sem bypass. Rodar regressão existente do Bridge e do simulador; CI para compilação ESP32 e testes pertinentes. Se compilação ou testes não forem executáveis, relatar exatamente o impedimento. Teste manual ponta a ponta só após conectividade apropriada e aprovação, sem ampliar exposição nesta etapa.

Entregar na branch e PR #11 existentes, sem merge, tag, release ou publicação Arduino. Preservar a API v1, o núcleo e a GUI. Não implementar sessão avançada (08.3), Cloudflare (08.4), Wokwi (08.5), GUI ou empacotamento. Reportar arquivos, decisões, testes efetivamente executados e pendências.

## Implementação entregue

A instalação, a interface pública e o roteiro de validação estão no [README da biblioteca](../../libraries/VirtualDriveClient/README.md).

- `VirtualDriveClient.cpp` serializa as operações do contrato, valida o resultado completo antes de atualizar o buffer e distingue rejeição confirmada de escrita incerta. A biblioteca não reenvia escritas.
- Na revisão 08.5.1, `VirtualDriveClient.cpp` usa `HTTPClient` e `WiFiClientSecure` nativos. `writeToStream()` recebe o corpo já decodificado, inclusive em respostas chunked. O cliente limita os bytes lidos e o tempo de recepção. Os documentos ArduinoJson usam pools temporários no heap. Na revisão 08.5.2, a sessão reutiliza o socket quando recebe uma resposta com comprimento definido e o servidor aceita keep-alive. O cliente encerra a conexão em `end()`. A primeira operação após o fechamento pode abrir outra conexão.
- O CI roda os testes de host com um dublê do SDK que exercita a serialização, a autenticação e a escolha do transporte. Também compila BasicRead e DriveCycle para `esp32:esp32:esp32`, com Arduino CLI 1.3.1, core 3.3.5 e ArduinoJson 6.21.5.
- A validação desta etapa usa compilação e transporte simulado. O usuário confirmou qualitativamente o roteiro de validação local (compilação); não foram fornecidos logs individuais. O ensaio de TLS com certificados reais no ESP32 e o ensaio ponta a ponta com a beta.1 ficam pendentes.

## Distribuição a avaliar na Etapa 08.5

O [guia de bibliotecas do Wokwi](https://docs.wokwi.com/guides/libraries#uploading-custom-libraries) reserva o upload de bibliotecas personalizadas a usuários pagantes. Para um exemplo no plano gratuito, vale testar se os fontes da biblioteca podem acompanhar o sketch como arquivos do projeto, com ArduinoJson via Gerenciador de Bibliotecas. Essa opção ainda precisa ser validada no simulador. Uma possível distribuição futura pelo Arduino Library Manager exige decisão de publicação separada.
