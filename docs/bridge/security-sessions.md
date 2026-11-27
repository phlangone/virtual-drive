# Etapa 08.3 — Segurança e gerenciamento de sessões

**Estado:** especificação para implementação.  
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
