# API HTTP v1

O Bridge encaminha operações de holding registers a um servidor Modbus TCP local do VirtualDrive. O endereço é base zero; destino fixo em 127.0.0.1, Unit ID 1, porta configurada na inicialização (1502 no laboratório). A conexão verifica FC43/MEI14 (VendorName VirtualDrive, ProductCode CFW500-EMU). O modelo do simulador continua responsável pela validação e pelo watchdog.

## Endpoints

Todos os endpoints exigem `Authorization: Bearer <token>`. Requisições POST usam `Content-Type: application/json`. Respostas JSON, sem cache (`Cache-Control: no-store`). Não há rota de login, descoberta pública, CORS permissivo ou interface web 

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

## Dados e limites

- Endereços PDU base zero; inteiro estrito 0–65535; sem offset +1. A API limita a leitura ao intervalo 0–849 (subconjunto atual do catálogo); o servidor decide se o endereço existe. Validar também o último endereço do intervalo.
- Valores brutos inteiros estritos 0–65535; negativos, booleanos, floats, strings numéricas e campos desconhecidos são rejeitados. Complemento de dois é responsabilidade do cliente.
- FC03: count 1–125. FC06: exatamente um valor. FC16: 1–123 valores contíguos.
- Escopo de escrita restrito: P0100, P0101 (rampas), P0133, P0134 (frequências mínima e máxima) e P0684, P0685 (comando e referência TCP do LAB05). Todo o intervalo de FC16 deve estar permitido antes do encaminhamento. O VirtualDrive valida escalas, limites de engenharia e permissões.
- Não aceitar FC arbitrária, coils, broadcast, endereços de rede, alterações de identidade ou operações de administração.

P0133 e P0134 usam os endereços 133 e 134 e escala de 0,1 Hz por unidade bruta. Por exemplo, `{"address":133,"values":[50,600]}` usa FC16 para configurar 5,0 Hz e 60,0 Hz. A API encaminha os valores brutos. A avaliação de consistência e a reação a parâmetros incompatíveis continuam no simulador.

## Erros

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
| 404 | not_found | Rota inexistente |
| 405 | method_not_allowed | Método não permitido |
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

## Transporte e segurança

O serviço HTTP escuta em loopback (porta padrão 8080), inclusive ao usar Quick Tunnel. O cliente Modbus é persistente, serializa operações e não repete automaticamente escritas. Rejeições de transporte/proxy podem não seguir o envelope JSON. Consulte os [limites, sessões e riscos](security.md) e o [guia de uso](README.md).
