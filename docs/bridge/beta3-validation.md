# Validação experimental da beta.3 no Windows

Em 17/12/2026, a validação experimental foi aprovada. O Quick Tunnel ficou disponível em cerca de dois minutos e o MVP de IIoT operou normalmente durante a sessão observada.

Para repetir o ensaio, use o ZIP Windows x64 da [pré-release v0.1.0-beta.3](https://github.com/phlangone/virtual-drive/releases/tag/v0.1.0-beta.3). Baixe também o arquivo `.sha256`. Compare o valor com o resultado de `Get-FileHash -Algorithm SHA256 .\<nome-do-ZIP>` no PowerShell. Extraia todo o ZIP e abra `VirtualDrive.exe`.

## Provisionamento e ciclo de vida

1. Com o motor parado, aplique **Pronto para TCP**. Em **Comunicação**, inicie Modbus TCP em `127.0.0.1`, Unit ID 1.
2. Em **Integração externa — Wokwi / IoT**, escolha **Cloudflare Quick Tunnel** e inicie uma sessão. Confirme o aviso de acesso externo.
3. Acompanhe **Solicitando Quick Tunnel…**, o estabelecimento da conexão, a espera pelo domínio e a validação HTTPS. A interface mostra a tentativa e o tempo decorrido. A URL, o token e o contador da sessão aparecem em **Sessão disponível**.
4. Quando as credenciais aparecerem, confirme que o contador começa com o tempo configurado. Selecione uma sessão curta em outro ensaio para observar a expiração. O prazo de preparação é separado.
5. Siga o [LAB06](../../labs/06-wokwi/README.md) no Wokwi Web com a VirtualDriveClient. Use somente dados fictícios e credenciais temporárias. Confira leitura, partida, reversão, parada e monitoramento. A verificação HTTPS feita pelo Desktop valida certificado e hostname. O modo educacional no Wokwi tem riscos próprios e a investigação do EOF com validação de CA permanece aberta.
6. Termine a sessão durante o monitoramento. Confira que as credenciais desaparecem e que o Modbus permanece ativo. Observe o watchdog conforme configurado no simulador. A GUI não deve emitir um comando de parada do motor. Confirme no Gerenciador de Tarefas que o `cloudflared.exe` da sessão terminou.
7. Repita com expiração, pausa/parada do Modbus e fechamento da aplicação. Inicie outra sessão e confirme que o Wokwi só volta a se comunicar com a URL e o token novos. Se a URL anterior ainda responder, a credencial antiga não deve ser aceita pelo Bridge.
8. Inicie outra sessão e cancele enquanto a GUI busca o túnel. Verifique que nenhuma credencial apareceu e que o processo filho encerrou. Se o domínio demorar, confira se o mesmo processo e a mesma tentativa permanecem ativos enquanto a GUI aguarda. Se ocorrer HTTP 429 na criação, confira o aviso na GUI e aguarde antes de iniciar outra operação. Copie apenas o diagnóstico abaixo do estado, sem compartilhar credenciais.

## Frequências mínima e máxima

Em uma sessão nova, com o motor parado, confirme a leitura de dois registradores a partir do endereço 133. Guarde os valores para restaurar ao final. No sketch local de diagnóstico com a mesma VirtualDriveClient, experimente `drive.writeHreg(133, 50)` e `drive.writeHreg(134, 600)`. Leia novamente os dois registradores e confira 5,0 Hz e 60,0 Hz na tela de parâmetros. Na mesma sessão, uma tentativa de escrita em 135 deve retornar HTTP 403, `address_not_allowed`. Restaure os parâmetros iniciais e encerre a sessão. Preserve o firmware versionado do laboratório e mantenha projetos contendo token em privado.

## Como o Bridge decide que o túnel está disponível

Por tentativa, o supervisor captura a URL e a porta local de métricas do processo. Cada sonda exige que `/ready` responda 200 e indique pelo menos uma conexão pronta. Em seguida, o DNS do sistema deve resolver o hostname e o `GET /api/v1/health` pelo endereço público deve retornar 200 e um corpo válido da API v1. A consulta usa HTTPS com CA e hostname verificados e um token exclusivo para essa rota. Ela não envia telegrama Modbus.

O supervisor espera até **30 s pela URL**. Depois de capturá-la, mantém o mesmo processo por até **240 s** enquanto aguarda métricas, conector, DNS e HTTPS. São exigidos três sucessos consecutivos, com intervalo de 5 s. Uma falha zera a sequência. O limite é de duas criações e 570 s de preparação, com tempo adicional para recolher o filho quando necessário. O protocolo do cloudflared continua automático.

Uma falha definitiva do processo ou o esgotamento da janela de disponibilidade pode levar a uma segunda criação após recolher o filho. Se a URL não for obtida em 30 s, a operação termina. Se o provisionamento retornar **HTTP 429**, a busca também termina. O binário incluído informa o código HTTP e não repassa o cabeçalho `Retry-After`. O operador deve aguardar antes de reiniciar a busca.

A GUI exibe os tempos relativos à tentativa para URL, primeira resolução DNS, primeira resposta HTTPS válida e conclusão. Os detalhes podem ser selecionados e copiados no Windows portátil. O diagnóstico distingue nome não encontrado (compatível com NXDOMAIN no resolvedor do sistema), outras falhas DNS, transporte TCP/TLS, HTTP, autenticação e término do filho. O texto bruto do cloudflared, URLs e credenciais ficam fora dos diagnósticos.

O commit TUN-11509 registra que o domínio podia demorar até dois minutos e que o cache negativo podia reter NXDOMAIN por até 60 s nos testes da Cloudflare. Os testes passaram a aguardar até quatro minutos pelo domínio e a usar backoff com jitter diante de HTTP 429. O VirtualDrive adota a mesma janela para o domínio e encerra a busca ao receber 429. [Commit oficial do cloudflared](https://github.com/cloudflare/cloudflared/commit/11136385a2).

A verificação confirma o alcance inicial a partir do Windows. O gateway do Wokwi e outros resolvedores podem apresentar resultados diferentes. Uma sessão já entregue não é substituída automaticamente. A causa interna do NXDOMAIN intermitente permanece desconhecida.
