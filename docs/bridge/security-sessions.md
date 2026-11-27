# Etapa 08.3 — Segurança e gerenciamento de sessões

**Estado:** aprovada pelo usuário em 27/11/2026 com base no CI do commit `5b8ab43`. Ensaio manual separado dispensado; validação externa pendente.  
**Branch:** `feature/wokwi-bridge` · PR #11 existente.  
**Base:** [API v1](api-v1.md), [cliente Arduino](arduino-client.md) e [ensaio local](local-validation.md).

## 1. Objetivo

Consolidar a proteção do Bridge antes de permitir a integração externa. A etapa 08.1 já implementa token de 256 bits, comparação em tempo constante, validação de Host e corpo, limites de taxa e concorrência, destino Modbus fixo e verificação de identidade, serialização das operações e ausência de retries de escrita. A 08.2 fornece cliente Arduino que exige TLS por padrão. Não duplicar esses controles nem reescrever o serviço.

Continuar exclusivamente em loopback, sem Cloudflare, Wokwi, GUI, portas de firewall, bind em 0.0.0.0 ou testes pela internet. Não publicar biblioteca/release, não fazer merge. O Bridge atende apenas ao emulador educacional; não é uma solução de segurança industrial nem um proxy para inversores físicos.

## 2. Modelo de ameaças e fronteiras

Documentar ativos (token de sessão, disponibilidade, controle simulado), superfícies (HTTP, cabeçalhos, JSON, rede, diagnóstico, CLI, Modbus local) e limites de confiança. Considerar requisições sem token, token vazado, replay durante a validade, esgotamento de recursos, conexão local indevida, redirecionamento, confusão de Host/proxy, tráfego malformado, operações fora do escopo, dependências e estado de escrita incerto.

Um token Bearer autoriza quem o possui; não identifica um usuário ou dispositivo individual. Não prometer proteção contra cliente autorizado malicioso, malware local, captura de credenciais no terminal, administrador da máquina, DDoS ou terceiros no caminho do futuro túnel. HTTPS futuro termina no provedor; HTTP entre agente local e Bridge permanece restrito ao loopback. Registrar riscos residuais e mitigação operacional. Não implementar JWT, OAuth, banco de dados, contas, criptografia própria nem proteção industrial.

## 3. Sessão local de duração limitada

Proposta de política inicial (decisão de projeto ajustável): uma sessão ativa por processo, duração absoluta padrão de 7200 s (2 h), configurável na CLI com `--session-ttl SECONDS`, entre 10 s e 28800 s (8 h). O limite curto serve aos ensaios. Não renovar por health, tráfego ou atividade; não emitir refresh token.

- Criar um componente pequeno e independente, por exemplo SessionManager em session.py, com relógio monotônico injetável para testes, geração secrets.token_urlsafe(32), estado ativo/expirado/revogado, prazo e operação local de revogação idempotente.
- Gerar token novo no início da sessão/processo, nunca reutilizar o anterior. Não aceitar token definido pelo cliente, salvar credenciais em disco, argumentos de linha de comando, URL ou logs. Entregar ao operador local somente uma vez (idealmente apenas após inicialização bem-sucedida); documentar que o terminal pode reter o conteúdo. Evitar cópias desnecessárias; não prometer zerar com segurança todas as cópias de strings do Python.
- Integrar a sessão a RequestGuard/create_app e ao ciclo de vida do serviço. Preservar testabilidade e fixtures, sem expor modo de autenticação desabilitada na CLI. A futura GUI deverá poder revogar a sessão por chamada interna, sem endpoint administrativo público.
- Na expiração ou revogação, negar qualquer nova operação com HTTP 401 e envelope existente unauthorized. Não revelar se o token era válido ou se expirou. Manter WWW-Authenticate: Bearer e no-store; manter limites para tentativas rejeitadas.
- Após expiração, o serviço HTTP pode permanecer escutando em loopback, mas nenhuma operação autenticada é permitida. A CLI permite ao operador encerrar (Ctrl+C) e reiniciar para nova sessão. Não adicionar endpoint de login, rotação ou administração. Não encerrar o VirtualDrive.
- Revogação e expiração não emitem comando Modbus de partida/parada nem alimentam o watchdog. Drenar transação que já foi enviada em prazo limitado e fechar a conexão Modbus; se for interrompida e o resultado da escrita não puder ser confirmado, preservar semântica write_outcome=unknown quando houver resposta HTTP. Nunca reenviar uma escrita.
- Revalidar a sessão antes do início de uma operação Modbus após leitura do corpo, espera pelo lock e conexão/identificação. Revalidar antes de cada nova troca, especialmente antes da emissão do FC06/FC16, para que uma requisição autorizada anteriormente mas ainda em espera não execute comando depois do encerramento. Definir o ponto de admissão da troca e tratar explicitamente corrida com a revogação: requisições já transmitidas não podem ser desfeitas. Fechamento deve ser coordenado com lock/cancelamento e não reabrir conexão após revogação. Expiração deve disparar limpeza mesmo sem novas requisições; tarefa de ciclo de vida com cancelamento no shutdown, sem polling Modbus.
- Não acrescentar keepalive de aplicação. A perda das leituras deve deixar atuar o watchdog configurado na beta.1 (P0313=1, P0806=5 s no roteiro). Documentar que a ação depende da parametrização e que não há garantia de parada em todos os perfis.

## 4. Endurecimento HTTP e transporte

Revisar os controles existentes e corrigir lacunas verificáveis, mantendo contrato v1 e compatibilidade com a biblioteca Arduino:

- Escuta e destino Modbus exclusivamente 127.0.0.1; manter Unit ID 1, FC43 de identificação e lista de escrita 100/101/684/685; sem ampliação de escopo. Não permitir destino fornecido pela requisição.
- Manter validação estrita de Host loopback, rejeição de duplicatas/ambiguidade de Authorization, Host e cabeçalhos relevantes; não confiar em Forwarded/X-Forwarded-For/Host. Conferir peer de loopback quando disponível no servidor real, com testes adequados; cabeçalhos do solicitante não provam origem. A autenticação continua obrigatória inclusive para health.
- Manter limites 4 KiB de corpo efetivo, 1 s para corpo, 10 req/s burst 20 por sessão e bucket separado para rejeições, máximo de oito requisições autenticadas e uma troca Modbus em andamento. Revisar limites de conexão, cabeçalhos, keep-alive, fila e prazos do Uvicorn/h11: configurar limites suportados e testar com servidor real local, distinguir limites ASGI de limites antes do parser. Não afirmar proteção total contra slowloris ou DDoS. Evitar alterar respostas JSON v1 para requisições válidas; documentar quando o servidor de transporte pode retornar erro fora do envelope.
- Rejeitar JSON com chaves duplicadas ou constantes inválidas, corpos ambíguos e parâmetros extras; verificar que nenhuma rejeição chega ao backend. Não implementar parser HTTP próprio no servidor.
- Sem CORS permissivo, cookies, redirecionamento, endpoint público de docs, query string, logs de headers, payloads ou tokens. Sanitizar logs, erros e diagnóstico. Se adicionar eventos, somente tipo, horário, estado e contadores limitados; sem credenciais, sem payload de comando ou identificação pessoal. Manter detalhes de erro existentes, incluindo exceção Modbus e escrita desconhecida.
- Revisar dependências e versões travadas da API e biblioteca, com ferramenta de auditoria se disponível. Reportar resultados e limitações; não atualizar dependências/núcleo de forma indiscriminada.
- Revisar integração com cliente Arduino existente: não alterar suas assinaturas públicas, TLS obrigatório por padrão, sem fallback inseguro, sem retries. Expirado/revogado deve continuar sendo erro 401 reconhecido pelo cliente. Não criar códigos novos sem revisar compatibilidade. Avaliar em documentação os limites atuais de HTTP do cliente (Content-Length obrigatório, sem chunked/compressão, 1 KiB de corpo e 2 KiB de headers), pois a futura passagem por um proxy poderá exigir adaptação na etapa 08.4.

## 5. Preparação da etapa 08.4 (apenas documentação)

Definir um checklist para o próximo componente: Quick Tunnel iniciado somente por ação explícita, com origem loopback e Host encaminhado para valor local aprovado (não relaxar validação nem confiar em cabeçalhos fornecidos pela internet), TLS verificado pelo ESP32, sem token em URL/log de túnel, sem encaminhar Modbus, sem portas de firewall. Verificar compatibilidade real do Host e framing HTTP do Cloudflare somente na próxima etapa. Processo do túnel deve ser encerrado com a sessão, expiração ou saída da aplicação, com revogação como primeira medida. Não implementar ou iniciar cloudflared nesta etapa, nem abrir URL pública. Quick Tunnel é serviço de teste sem SLA; não garantir disponibilidade perene.

## 6. Testes e aceitação

- Testes de sessão com relógio injetável: limites de TTL, fronteira temporal exata, atividade não renova prazo, token novo após reinício, expiração/revogação idempotente, token inválido e erros indistinguíveis, sem credenciais em logs/respostas.
- Testes de concorrência: corpo lento, operação aguardando lock, conexão/identificação em curso, expiração antes da escrita, operação já enviada ao expirar/revogar, ausência de novas trocas, fechamento coordenado, shutdown e ausência de retries. Testar com backend simulado e TcpAdapter real, sem acessar rede externa.
- Regressão dos controles existentes e testes negativos HTTP locais, incluindo framing/headers reais via Uvicorn/h11 quando possível, rate limit, corpo excessivo e watchdog sem atividade. Verificar que health não gera telegrama, sessão revogada não gera novos telegramas e parada por rampa com watchdog configurado no simulador. Não fabricar evidência de motor físico.
- Executar suítes Python em Windows/Linux no CI e manter workflow Arduino (host e compilação dos dois exemplos); testar reconhecimento do 401 e ausência de retry. Não atribuir testes de TLS real aos dublês.
- Criar roteiro manual curto em Markdown com comandos Windows PowerShell 5.1/7 compatíveis (usar Authorization em Headers, sem parâmetros exclusivos de PS7), geração/expiração/revogação de token, tentativa não autenticada, token anterior após reinício, funcionamento nominal e observação do watchdog. Usar exclusivamente loopback e release beta.1. Evitar registrar token em capturas. Não declarar ensaio manual aprovado sem execução.
- Entregar relatório de mudanças, decisões, ameaças/riscos residuais, resultados efetivos de testes, instruções locais e gate de prontidão para 08.4. Manter PR #11 e branch, sem merge ou publicação.

## 7. Organização sugerida

Preservar módulos existentes. Adicionar session.py e testes focados em sessões, ajustando security.py, api.py, modbus_client.py e CLI somente conforme necessário. Documentar política e roteiro em docs/bridge; preservar comentários/docstrings/documentação PT-BR e identificadores ingleses. Evitar infraestrutura desnecessária.

A aprovação desta etapa significa prontidão para iniciar a implementação controlada do túnel; não significa certificação de segurança, serviço público validado ou aprovação do LAB06.

## 8. Arquitetura implementada

Uma sessão por processo com TTL absoluto monotônico de 7200 s, configurável de 10 a 28800 s. A CLI entrega a credencial uma vez, depois da inicialização do servidor. A expiração e a revogação descartam a referência do Bridge ao token. O terminal, o aplicativo cliente e o runtime Python podem conservar cópias. Ctrl+C inicia a revogação. A chamada interna `SessionManager.revoke()` fica restrita ao loop proprietário e pode ser usada enquanto o HTTP continua escutando. Após a invalidação, o Bridge responde com o mesmo envelope 401 `unauthorized` para o token anterior, para um token incorreto e para ausência de token, sujeito ao limite de rejeições.

A autorização HTTP ocorre antes da leitura do corpo e é revalidada antes do acesso Modbus. O cliente revalida depois do lock e das esperas de conexão e identificação. O callback de envio do PyModbus revalida imediatamente antes da montagem e emissão de cada PDU. Revogação, expiração e emissão são serializadas no mesmo loop. Uma troca que passou pelo callback pode terminar no prazo de I/O de 2 s. Se houver confirmação, o resultado é preservado. Se uma escrita enviada ficar sem confirmação e houver resposta HTTP, retorna `write_outcome: "unknown"`. O fechamento adquire o mesmo lock e ocorre também se a sessão vencer com a conexão ociosa. O Bridge não emite comandos de parada ou de keepalive.

| Camada | Controles |
| --- | --- |
| Uvicorn/h11 | Loopback IPv4, limiar de concorrência 32, backlog 32, keep-alive ocioso 2 s, encerramento gracioso 8 s e 8 KiB para evento incompleto do h11. Sem proxy headers, WebSocket ou log de acesso. |
| ASGI/HTTP | Peer IPv4 local quando disponível, Host local, até 64 cabeçalhos e 8 KiB agregados, 4 KiB de corpo efetivo em 1 s. Rejeita duplicatas visíveis de cabeçalhos relevantes, Content-Length com Transfer-Encoding, codificação de conteúdo, consultas em URL e JSON ambíguo. |
| Aplicação | 10 req/s e burst 20 por grupo (sessão e rejeições), até 8 requisições autenticadas ativas e até 250 ms de espera pela única troca Modbus. |

O limite de evento do h11 atua sobre eventos incompletos. A contagem ASGI só ocorre depois do parsing. O h11 pode consolidar Content-Length idênticos antes de entregar o cabeçalho ao ASGI. Valores conflitantes são rejeitados no transporte. Rejeições do transporte podem chegar como 400 ou 503 fora do envelope v1. Backlog e keep-alive não impõem prazo absoluto para os primeiros cabeçalhos ou limite rígido para todas as conexões TCP aceitas. A [documentação do Uvicorn](https://uvicorn.dev/server-behavior/) descreve a admissão e os prazos do servidor.

## 9. Modelo de ameaças

Os ativos são o token, a disponibilidade do Bridge, a integridade da telemetria e dos comandos do motor simulado. O processo HTTP confia no peer loopback reportado pelo socket, em uma sessão válida e no destino Modbus local identificado. Tanto o Bearer quanto a identificação Modbus têm limites. Um cliente que tem o token possui a mesma capacidade de enviar comandos que o operador original. A identificação FC43 apenas confirma atributos esperados do emulador.

| Superfície e ameaça | Controle aplicado | Risco residual |
| --- | --- | --- |
| Token ausente, vazado ou reutilizado | Bearer aleatório, comparação em tempo constante, entrega única, validade absoluta, revogação e limite de tentativas | Replay é possível durante a validade. Malware, administrador e captura do terminal podem obter o token. Revogar e reiniciar se houver suspeita de vazamento. |
| HTTP, Host, diagnóstico e caminho de rede | Peer e Host locais, cabeçalhos de proxy ignorados, sem referências a comandos ou credenciais em logs de acesso, sem redirecionamento e com resposta sem cache | Outro processo local pode tentar acesso. Com túnel, o provedor termina o TLS e passa a integrar a fronteira de confiança. |
| JSON e framing ambíguos | Validação de tipos, chaves únicas, UTF-8, limites de cabeçalhos e corpo, saneamento de erros | Carga pré-ASGI e abuso por detentor do token podem consumir recursos. Os limites locais não cobrem DDoS ou todo cenário de slowloris. |
| Conexão ou operação Modbus indevida | Destino e Unit ID fixos, identidade FC43, escopo de escrita restrito, lock e revalidação antes do PDU | Processo local com controle do destino pode imitar a identidade. O Bridge atende ao simulador educacional. |
| Estado incerto, duplicação e encerramento | Drenagem limitada, ausência de retries e retorno de resultado incerto quando aplicável | A resposta pode se perder após aplicação. Conferir registradores e telemetria antes de decidir sobre novo comando. A parada por watchdog depende do perfil. |
| Dependências | Versões diretas revisadas, regressão e auditoria do ambiente Python resolvido | Advisories podem ser publicados depois e a composição transitiva pode variar. A auditoria Python não cobre SDK, firmware, sistema operacional nem o futuro proxy. |

## 10. Auditoria de dependências

Em 27/11/2026, `pip-audit 2.10.1` consultou a fonte PyPI para os 17 pacotes resolvidos de uma instalação limpa Python 3.11 com `.[bridge]`, incluindo FastAPI 0.165.0, Starlette 1.10.0, Uvicorn 0.54.0, h11 0.16.0, Pydantic 2.14.4 e PyModbus 3.11.4. O resultado foi **nenhuma vulnerabilidade conhecida retornada para esse conjunto**. Procedimento de reprodução com `pip-audit` instalado no ambiente de ferramentas.

```sh
python -m pip freeze --exclude-editable > bridge-runtime.txt
pip-audit --no-deps --disable-pip --strict -r bridge-runtime.txt
```

A consulta OSV para ArduinoJson 6.21.5 no ecossistema OSS-Fuzz retornou lista vazia, mas o mantenedor publicou um aviso de acesso fora dos limites no parser que afeta essa versão. O projeto passou a exigir **ArduinoJson 6.21.6**, a correção publicada para a série 6. O contrato HTTP, o código C++ do cliente e suas assinaturas públicas foram preservados. Consulte o [aviso do mantenedor](https://arduinojson.org/news/2026/03/02/security-update/) e a [API do OSV](https://google.github.io/osv.dev/api/).

O core Arduino ESP32 3.3.5 é a base de compilação desta etapa. Os sketches não habilitam os serviços BLE, Bluetooth Classic, provisionamento ou servidor WebSocket mencionados em vários avisos do ESP-IDF. A cobertura do SDK embarcado segue parcial. Antes do ensaio HTTPS, conferir o ESP-IDF e o Mbed TLS efetivamente embarcados, analisar os advisories aplicáveis a Wi-Fi cliente, lwIP e TLS e revalidar se houver necessidade de atualizar o core. Consulte os [avisos do Arduino ESP32](https://github.com/espressif/arduino-esp32/security/advisories) e o [painel oficial do ESP-IDF](https://espressif.github.io/esp-idf-security-dashboard/).

## 11. Gate de implementação da 08.4

- Etapa aprovada por CI; o usuário dispensou o [ensaio local manual de sessão](security-validation.md). Não registrar execução manual. A validação externa continua obrigatória antes de concluir a integração.
- Em 08.4, iniciar o Quick Tunnel por ação explícita, com origem HTTP somente em loopback e Host encaminhado para um valor local aprovado. Manter o destino Modbus fora do túnel e preservar o firewall.
- Tratar o ponto de terminação TLS como fronteira de confiança, preservar a validação de CA e hostname no ESP32 e proteger o Bearer de URLs e logs.
- Verificar o framing entregue pelo proxy e a resposta às falhas. O Arduino exige Content-Length e JSON sem compressão ou chunked, com limite de 1 KiB de corpo e 2 KiB de cabeçalhos. Confirmar que os erros do proxy preservam a interpretação conservadora de escritas e não causam reenvio.
- Revogar a sessão antes de encerrar o processo do túnel. Confirmar o encerramento por expiração, revogação e saída. O Quick Tunnel é voltado a ensaios e não oferece SLA.

## 12. Registro de aprovação

Em 27/11/2026 o usuário optou pela aceitação exclusivamente por CI. No commit `5b8ab43`, os jobs Bridge e regressão em Windows/Linux ([Tests](https://github.com/phlangone/virtual-drive/actions/runs/45999320292)), testes C++ e compilação ESP32 ([Arduino client](https://github.com/phlangone/virtual-drive/actions/runs/45999320389)) e [empacotamento Windows](https://github.com/phlangone/virtual-drive/actions/runs/45999320313) concluíram com sucesso. O ensaio manual não foi executado nesta etapa. A aprovação permite iniciar 08.4, não comprova segurança externa, TLS real ou LAB06.
