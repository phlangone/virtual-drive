# Etapa 08.1 — VirtualDrive Bridge: API HTTP e conversão Modbus TCP

**Estado:** especificação proposta para implementação e revisão.  
**Base:** VirtualDrive v0.1.0-beta.1, PyModbus 3.11.4.  
**Branch:** `feature/wokwi-bridge`.

## 1. Objetivo e limites

Validar localmente um serviço HTTP independente que encaminha operações de registradores ao servidor Modbus TCP já existente na beta.1. A API é um transporte alternativo para o futuro cliente Arduino, não Modbus TCP ponta a ponta. O modelo, catálogo, permissões, watchdog, relógio e diagnóstico do simulador continuam sendo a fonte de verdade.

O Bridge deve funcionar em processo próprio, sem iniciar ou modificar o VirtualDrive. A instalação do núcleo e da GUI existentes permanece inalterada. Não implementar nesta etapa Cloudflare, Wokwi, biblioteca Arduino, GUI, empacotamento, MQTT, contas de usuário ou exposição externa. Não abrir portas de firewall nem publicar serviços. Nenhum merge ou release sem aprovação.

## 2. Arquitetura

```mermaid
flowchart LR
    C["Cliente HTTP local"] --> A["API HTTP / FastAPI"]
    A --> S["Autenticação e validação"]
    S --> M["Cliente Modbus TCP / PyModbus"]
    M --> V["VirtualDrive beta.1"]
```

- HTTP: 127.0.0.1:8080.
- Modbus TCP: 127.0.0.1:1502, Unit ID 1.
- Endereços e portas locais configurados no início do processo; portas de teste efêmeras permitidas internamente. O endereço de destino deve ser fixo no loopback e nunca recebido por requisição. Não aceitar hostname, URL, proxy de destino, host arbitrário nem Unit ID fornecido pelo cliente.
- Um cliente assíncrono Modbus persistente, com transações serializadas; conectar sob demanda, encerrar no shutdown. Sem fila ilimitada ou cache de telemetria.
- Verificar identificação FC43/MEI14 na abertura/reabertura da conexão: VendorName VirtualDrive e ProductCode CFW500-EMU. A identificação é uma defesa adicional contra conexão acidental a outro equipamento, não autenticação criptográfica. Falhar fechado se não corresponder.
- Encaminhar requisições usando a API do PyModbus 3.11.4 (`device_id=1`, `count=`), sem reimplementar enquadramento. FC43 utilizado apenas internamente.

## 3. Contrato HTTP v1

Todos os endpoints exigem `Authorization: Bearer <token>`. Requisições POST usam `Content-Type: application/json`. Respostas JSON, sem cache (`Cache-Control: no-store`). Não há rota de login, descoberta pública, CORS permissivo ou interface web nesta etapa.

| Método | Rota | Corpo | Função |
| --- | --- | --- | --- |
| GET | /api/v1/health | — | Estado do serviço e último estado conhecido do destino |
| POST | /api/v1/modbus/read | {"address":5,"count":1} | FC03 |
| POST | /api/v1/modbus/write | {"address":100,"value":50} | FC06 |
| POST | /api/v1/modbus/write-multiple | {"address":684,"values":[23,4096]} | FC16 |

Exemplo de leitura bem-sucedida, HTTP 200:

```json
{"ok":true,"address":5,"values":[300]}
```

Exemplo de escrita bem-sucedida, HTTP 200 (após resposta Modbus válida):

```json
{"ok":true,"address":684,"count":2}
```

FC06 retorna o mesmo formato com count=1. Não confundir confirmação de escrita com movimento efetivo do motor. FC16 deve gerar exatamente uma transação Modbus, não uma sequência de FC06.

Health, HTTP 200 mesmo com destino indisponível:

```json
{"ok":true,"api_version":"1","modbus":"connected"}
```

Estados de modbus: unknown, connected, disconnected. Health apenas informa o estado observado; não gera telegrama nem rearma watchdog. Não garantir atualidade de connected sem requisição real.

## 4. Dados e limites

- Endereços PDU base zero; inteiro estrito 0–65535; sem offset +1. O MVP limita a leitura ao intervalo 0–849 (subconjunto atual do catálogo); o servidor decide se o endereço existe. Validar também o último endereço do intervalo.
- Valores brutos inteiros estritos 0–65535; negativos, booleanos, floats, strings numéricas e campos desconhecidos são rejeitados. Complemento de dois é responsabilidade do cliente.
- FC03: count 1–125. FC06: exatamente um valor. FC16: 1–123 valores contíguos.
- Escopo inicial de escrita deliberadamente restrito: P0100, P0101, P0684 e P0685 (rampas e comando/referência TCP do LAB05). Todo o intervalo de FC16 deve estar permitido antes do encaminhamento. Ampliar somente após revisão de segurança. Não criar segunda tabela de escalas, limites de engenharia ou permissões; o VirtualDrive valida essas regras.
- Não aceitar FC arbitrária, coils, broadcast, endereços de rede, alterações de identidade ou operações de administração.

## 5. Erros

Formato uniforme:
```json
{"ok":false,"error":{"code":"modbus_exception","message":"Operação rejeitada pelo inversor.","modbus_exception":2}}
```

Campo modbus_exception somente quando existir resposta de exceção Modbus real. Campo opcional write_outcome="unknown" quando não se puder determinar se uma escrita foi aplicada. Não retornar traceback, token ou detalhes internos.

| HTTP | code | Condição |
| --- | --- | --- |
| 400 | invalid_json | JSON malformado |
| 401 | unauthorized | Token ausente ou inválido; WWW-Authenticate: Bearer |
| 403 | address_not_allowed | Intervalo fora do escopo permitido |
| 413 | body_too_large | Corpo acima do limite |
| 415 | unsupported_media_type | POST sem JSON |
| 422 | invalid_request | Campos/tipos/faixas inválidos |
| 422 | modbus_exception | Exceção Modbus válida, preservar exception code |
| 429 | rate_limited / busy | Limite de taxa ou capacidade |
| 502 | invalid_modbus_response | Resposta inesperada, identificação incompatível |
| 503 | modbus_unavailable | Não foi possível conectar |
| 504 | modbus_timeout | Sem resposta no prazo |
| 500 | internal_error | Falha interna não prevista |

Distinguir erro de transporte de rejeição do inversor. Em timeout ou desconexão depois de transmitir uma escrita, declarar resultado desconhecido; não reenviar automaticamente nem alegar que não foi aplicada. Desabilitar retries de transação do PyModbus e implementar reconexão apenas para a próxima requisição independente.

## 6. Segurança e ciclo de vida

Local-only nesta entrega, inclusive em testes manuais. Limites iniciais propostos (ajustáveis após ensaio):

- Token aleatório de 256 bits gerado com secrets.token_urlsafe(32) por processo; entregue ao operador local uma única vez, mantido em memória e revogado ao encerrar. Nunca incluir em URL, logs, arquivos versionados ou resposta HTTP. Usar comparação de tempo constante.
- Autenticar antes de encaminhar ou processar corpo grande; limite efetivo de 4 KiB, inclusive transferência chunked/sem Content-Length; recusar corpo excedente antes de decodificar JSON.
- Taxa global por sessão: 10 requisições/s, burst 20; usar relógio monotônico. Limitar também tentativas não autenticadas e requisições concorrentes (ex.: máximo 8 em processamento, uma transação Modbus ativa). Sem fila ilimitada. Responder 429 com Retry-After quando cabível.
- Prazo de conexão/operação de aproximadamente 2 s cada; espera de admissão limitada a 250 ms. Definir prazo total explícito e testá-lo. Cancelamento deve preservar integridade da conexão; fechar conexão se estado ficar incerto.
- Não ativar docs/OpenAPI automaticamente; manter habilitação apenas opcional em desenvolvimento local autenticado ou documentação estática. Validar Host local, ignorar cabeçalhos de proxy não confiáveis; evitar logs de corpos e headers.
- Sem comandos automáticos de partida/reconexão. Ao encerrar, fechar conexões; não simular telegramas periódicos de health. A parada do motor diante da perda de comunicação depende da parametrização do watchdog no VirtualDrive. Para o laboratório, P0313=1 e P0806=5 s. Não alegar função de segurança industrial.
- Não iniciar túnel até completar revisão e endurecimento de segurança da Etapa 08.3. Token temporário não é proteção suficiente contra todo abuso de um serviço público.

## 7. Organização e dependências

```text
src/virtualdrive/bridge/
  __init__.py
  __main__.py
  api.py
  schemas.py
  modbus_client.py
  security.py
tests/bridge/
  test_api.py
  test_security.py
  test_modbus_integration.py
docs/bridge/
  api-v1.md
  local-validation.md
```

FastAPI, Uvicorn e Pydantic em extra opcional `bridge`; HTTPX e dependências de testes em extra de desenvolvimento apropriado. Selecionar e fixar versões compatíveis com Python 3.11 e PyModbus 3.11.4, documentar a escolha e verificar instalação limpa. Não atualizar PyModbus ou dependências existentes sem necessidade. Sem dependências do Bridge na GUI ou no pacote da release atual. CLI proposta: `python -m virtualdrive.bridge`, opções de portas locais, token gerado ao iniciar. Identificadores em inglês, comentários, docstrings e documentação em PT-BR; mensagens de erro estáveis e códigos em inglês.

## 8. Testes automatizados e ensaio manual

Testes unitários da API e segurança com cliente simulado: contratos, autenticação, tipos estritos, limites incluindo overflow e chunked, campos extras, métodos não suportados, taxa e concorrência, health sem acesso Modbus, erros sanitizados, timeout, shutdown e ausência de retries de escrita.

Testes de integração usando TcpAdapter real e DriveModel em porta efêmera, sem alterar core: FC03 P0100; FC06 P0100=50; FC16 P0684/P0685=[23,4096]; leitura P0680/P0681 e P0005; reversão [19,4096]; parada P0684=18; exceções por endereço não mapeado; rejeição de escrita fora da lista antes do transporte; servidor indisponível/pausado; reconexão sem novo comando de partida; health não rearma watchdog. Verificar identificação de destino. Testar Windows e Linux no CI, mantendo suíte atual. Usar relógio/testes determinísticos onde possível.

Ensaio na release real: perfil Pronto para TCP, loopback 1502, Unit ID 1, watchdog 5 s e ação 1; Bridge separado na porta 8080; scripts PowerShell/curl ou Python documentados com leitura, rampas, giro, reversão, parada e polling suficiente para evitar timeout involuntário. Registrar valores observados e diagnóstico RX/TX. Não marcar ensaio manual aprovado antes da execução do usuário.

## 9. Critérios de conclusão

1. A API é executável independentemente do código da GUI.
2. Leitura e escrita HTTP resultam em telegramas Modbus reais e comportamento equivalente ao LAB05.
3. Requisições não autorizadas ou fora do escopo não chegam ao simulador.
4. Falhas de comunicação retornam erros distinguíveis; escrita ambígua não é repetida.
5. Health não alimenta watchdog, shutdown fecha sockets, servidor só escuta loopback.
6. Testes novos e regressão aprovados em Windows/Linux; evidências e limitações reportadas.
7. Roteiro de ensaio local documentado e confirmação manual pendente até execução.
8. Trabalho entregue na branch feature/wokwi-bridge, com PR para revisão, sem merge, tag ou nova release.

## Referências

- [PyModbus 3.11.4 — Client](https://pymodbus.readthedocs.io/en/v3.11.4/source/client.html)
- [Especificação de parâmetros](../parameter-specification.md)
- [LAB05](../../labs/05-modbus-tcp/README.md)
- [Arquitetura existente](../architecture.md)
