# Etapa 08.4 — Integração Cloudflare Quick Tunnel

**Estado:** especificação para implementação.  
**Branch:** feature/wokwi-bridge · PR #11 existente.  
**Base:** API v1, biblioteca VirtualDriveClient, segurança e sessões 08.3 aprovada por CI no commit 5b8ab43. Ensaio manual separado dispensado pelo usuário.

## 1. Objetivo e escopo

Implementar gerenciamento opcional do processo cloudflared Quick Tunnel, independente da GUI, usando o Bridge e a sessão existentes. Expor apenas a API HTTP autenticada do emulador através de uma URL HTTPS temporária. Preservar bind HTTP e destino Modbus em 127.0.0.1, porta HTTP padrão 8080 e Modbus 1502. Nenhuma exposição de Modbus, redirecionamento de porta, instalação de serviço, alteração de firewall ou configuração de rede.

Cloudflare é um provedor substituível e um intermediário de confiança para TLS; Quick Tunnel é destinado a desenvolvimento, sem SLA, URL estável ou garantia de gratuidade futura. Não exigir conta, domínio próprio nem credencial de Cloudflare para o caminho Quick Tunnel. Não implementar GUI, Wokwi/LAB06, empacotamento ou publicação de biblioteca nesta etapa. Não alterar núcleo/modelo. Não fazer merge/tag/release.

## 2. Arquitetura e operação

Criar módulo tunnel.py ou equivalente, com interface pequena e independente da GUI, integrável no futuro a um controlador. Proposta de CLI: python -m virtualdrive.bridge --tunnel, com opção --cloudflared-path para binário explícito. Sem flag, comportamento local anterior permanece idêntico. Não baixar/executar automaticamente binário externo nem registrar serviço. Documentar obtenção oficial, versão efetivamente testada, integridade e dependências de plataforma. Verificar disponibilidade/versão antes da exposição; manter versões e origem auditáveis. Não alterar configuração global do cloudflared do usuário; se houver conflito com configuração existente, falhar com orientação, sem renomear arquivos.

Somente iniciar túnel após servidor HTTP local pronto, sessão ativa e decisão explícita do operador. Construir argumentos fixos como array (sem shell), origem HTTP exatamente 127.0.0.1:porta do Bridge e Host de origem local aprovado. Confirmar flags na versão escolhida; exemplo a verificar:

```text
cloudflared tunnel --url http://127.0.0.1:8080 --http-host-header 127.0.0.1:8080
```

Manter Host/peer validation da 08.3. Não aceitar Host externo arbitrário, relaxar autenticação ou confiar em X-Forwarded-* como identidade. Não passar token do Bridge em argumentos, ambiente do subprocesso, URL ou logs. Usar ambiente mínimo apropriado à plataforma, sem encaminhar credenciais desnecessárias. Não habilitar logs debug, atualização automática ou métricas acessíveis externamente; verificar comportamento da versão escolhida. O processo deve ser exclusivamente o subprocesso criado pelo Bridge, não serviço externo existente.

Extrair e validar URL HTTPS de hostname ASCII com sufixo exato .trycloudflare.com, sem userinfo, query, fragmento, porta arbitrária ou caminhos; aceitar somente formato esperado de saída do processo e limitar buffers de stdout/stderr. Tratar ambas as streams sem bloqueio. Apresentar URL base incluindo /api/v1 e token separadamente ao operador, uma vez; não registrar token em logs. Não assumir que a presença da URL significa prontidão. Estados sugeridos: stopped, starting, running, stopping, failed; informar estado e motivo sanitizado. Definir prazo de inicialização (proposta 30 s) e comprovar prontidão HTTP autenticada via HTTPS (health sem telegrama) se e quando teste externo for explicitamente autorizado. Não seguir redirects nem aceitar TLS inválido. URL detectada mas não verificada deve ser distinguida de pronta. Não expor endpoint de administração nem iniciar comandos de motor durante probe.

## 3. Ciclo de vida e falhas

Integrar com SessionManager.wait_invalidated() e ciclo de vida do BridgeServer, no loop proprietário. Na expiração, revogação, Ctrl+C, falha de inicialização do túnel, saída inesperada do filho ou shutdown, invalidar sessão antes de encerrar exposição, conforme aplicável. Coordenar drenagem do Modbus já admitido; não enviar movimento/parada adicional, não gerar keepalive Modbus. Encerrar apenas processo criado pelo Bridge; terminate com prazo limitado, kill como fallback, aguardar saída, fechar pipes e cancelar tarefas sem processos órfãos em encerramentos normais/falhas tratáveis. Tratar Windows e Linux; documentar limite diante de encerramento abrupto do processo pai ou falha do SO. Não prometer encerramento garantido nesses cenários. Não reiniciar túnel nem sessão automaticamente; nova execução explícita gera novo token/URL. Se sessão expirou antes da URL ficar disponível, não publicar URL nem reativar sessão. Manter comportamento local sem túnel.

## 4. Compatibilidade com HTTPS e cliente Arduino

Verificar documentação e implementação da versão do cloudflared. O Host de origem deve ser reescrito pelo agente, não pelo cliente público. O provedor termina TLS; validar certificado/hostname e cadeia confiável na biblioteca ESP32, nunca setInsecure ou fallback HTTP. Documentar como escolher CA de confiança e sincronizar relógio; não fixar certificado de folha ou presumir cadeia permanente. Revisar os advisories aplicáveis ao core ESP32/ESP-IDF/Mbed TLS conforme pendência da 08.3, reportar limites e mudanças justificadas.

Avaliar framing atual do cliente (Content-Length obrigatório, limite de 1 KiB de corpo, 2 KiB de headers, sem chunked/compressão) em face de respostas de proxy, headers adicionais, erros não JSON e redirects. Se necessário, implementar suporte estritamente limitado a HTTP framing adicional, com testes de host para cabeçalhos/corpos truncados, chunked se necessário, tamanho agregado, prazo total de recepção e resposta ambígua de escrita. Não aumentar limites arbitrariamente, não repetir escritas, não seguir redirects, não aceitar compressão sem limite, preservar assinaturas públicas e contrato API v1. Se compatibilidade real depender de túnel externo, preparar teste opt-in e registrar pendência até executá-lo; não afirmar que proxy real foi testado com mocks. Nenhum túnel deve ser aberto pelo Work ou pelo CI sem autorização explícita para exposição externa.

## 5. Testes e critérios de aceitação

- Testes de processo com executável dublê ou injeção de fábrica: argumentos e destino fixos, ausência de segredo, saída fragmentada, URL inválida/duplicada, timeout, saída inesperada, revogação/expiração durante inicialização e execução, cleanup normal e fallback, ausência de início automático, recuperação sem reinício automático. Exercitar Windows/Linux e processo real local simulado quando possível.
- Testar que modo padrão continua loopback, API v1 e segurança não regrediram; health não gera telegrama. Regressão Python e C++/compilação ESP32 no CI, sem rede pública nem credenciais reais.
- Testes de integração locais com proxy simulado para Host e framing; verificar respostas inválidas e escrita incerta sem repetição.
- Documentar roteiro opt-in para o usuário executar após revisão: instalar cloudflared oficial; iniciar beta.1 e Bridge; verificar URL e health via HTTPS com token em header; 401 sem token e com token inválido; leitura P0005 e ciclo LAB05 via HTTP; confirmar Modbus em loopback, expiração/revogação e encerramento do subprocesso, URL anterior indisponível após término (eventual atraso do provedor), token antigo rejeitado. Usar comandos compatíveis com Windows PowerShell 5.1/7, sem token em URL, histórico, prints ou capturas; não desativar TLS. Não executar a partir de CI. Incluir passos de verificação de segurança antes do primeiro acesso, manter teste externo opcional e aguardar autorização.
- Registrar riscos residuais, limitações do Quick Tunnel, compatibilidade de framing real pendente até teste, testes efetivamente executados e condições para avançar à 08.5. CI verde permite revisão, não comprova conectividade externa. Wokwi e ESP32 real com TLS ficam para validação seguinte.

## 6. Referências oficiais

- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://developers.cloudflare.com/tunnel/reference/origin-parameters/
- https://developers.cloudflare.com/tunnel/reference/run-parameters/
- https://github.com/cloudflare/cloudflared/releases
- [Segurança e sessões](security-sessions.md)
- [API v1](api-v1.md)
- [Cliente Arduino](arduino-client.md)
