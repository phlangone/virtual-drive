# Validação experimental da beta.3 no Windows

Use o ZIP Windows x64 gerado pelo CI da candidata. Baixe também o arquivo `.sha256`. Compare o valor com o resultado de `Get-FileHash -Algorithm SHA256 .\<nome-do-ZIP>` no PowerShell. Extraia todo o ZIP e abra `VirtualDrive.exe`.

## Provisionamento e ciclo de vida

1. Com o motor parado, aplique **Pronto para TCP**. Em **Comunicação**, inicie Modbus TCP em `127.0.0.1`, Unit ID 1.
2. Em **Integração externa — Wokwi / IoT**, escolha **Cloudflare Quick Tunnel** e inicie uma sessão. Confirme o aviso de acesso externo.
3. Verifique que **Buscando túnel disponível… (tentativa 1 de 5)** aparece sem URL, token ou contador. A interface deve responder durante a busca. Se uma tentativa falhar, observe o avanço e aguarde as demais.
4. Quando as credenciais aparecerem, confirme que o contador começa com o tempo configurado. Selecione uma sessão curta em outro ensaio para observar a expiração. O prazo de preparação é separado.
5. Siga o [LAB06](../../labs/06-wokwi/README.md) no Wokwi Web com a VirtualDriveClient. Use somente dados fictícios e credenciais temporárias. Confira leitura, partida, reversão, parada e monitoramento. A verificação HTTPS feita pelo Desktop valida certificado e hostname. O modo educacional no Wokwi tem riscos próprios e a investigação do EOF com validação de CA permanece aberta.
6. Termine a sessão durante o monitoramento. Confira que as credenciais desaparecem e que o Modbus permanece ativo. Observe o watchdog conforme configurado no simulador. A GUI não deve emitir um comando de parada do motor. Confirme no Gerenciador de Tarefas que o `cloudflared.exe` da sessão terminou.
7. Repita com expiração, pausa/parada do Modbus e fechamento da aplicação. Inicie outra sessão e confirme que o Wokwi só volta a se comunicar com a URL e o token novos. Se a URL anterior ainda responder, a credencial antiga não deve ser aceita pelo Bridge.
8. Inicie outra sessão e cancele enquanto a GUI busca o túnel. Verifique que nenhuma credencial apareceu e que o processo filho encerrou. Em caso de falha espontânea de provisionamento, verifique a recuperação. Se todas as tentativas falharem, confirme que a GUI informa indisponibilidade e permite uma nova sessão. Registre apenas a tentativa e o estágio da falha, sem compartilhar credenciais.

## Frequências mínima e máxima

Em uma sessão nova, com o motor parado, confirme a leitura de dois registradores a partir do endereço 133. Guarde os valores para restaurar ao final. No sketch local de diagnóstico com a mesma VirtualDriveClient, experimente `drive.writeHreg(133, 50)` e `drive.writeHreg(134, 600)`. Leia novamente os dois registradores e confira 5,0 Hz e 60,0 Hz na tela de parâmetros. Na mesma sessão, uma tentativa de escrita em 135 deve retornar HTTP 403, `address_not_allowed`. Restaure os parâmetros iniciais e encerre a sessão. Preserve o firmware versionado do laboratório e mantenha projetos contendo token em privado.

## Como o Bridge decide que o túnel está disponível

Por tentativa, o supervisor captura a URL e a porta local de métricas do processo. Cada sonda exige que `/ready` responda 200 e indique pelo menos uma conexão pronta. Em seguida, o DNS do sistema deve resolver o hostname e o `GET /api/v1/health` pelo endereço público deve retornar 200 e um corpo válido da API v1. A consulta usa HTTPS com CA e hostname verificados e um token exclusivo para essa rota. Ela não envia telegrama Modbus.

São exigidos três sucessos consecutivos, com intervalo de 2 s. Uma falha zera a sequência. Cada tentativa tem 30 s para iniciar e validar, seguidos de até 3 s entre tentativas, depois de revogar a credencial de sonda e recolher o processo anterior. O máximo é cinco tentativas, além da consulta de versão e do tempo de limpeza dos processos. O log registra a tentativa, a etapa observada e, em falhas de prazo ou término inesperado, a contagem de linhas de erro do cloudflared. O conteúdo das linhas fica fora do diagnóstico.

A verificação confirma o alcance inicial a partir do Windows. O gateway do Wokwi e outros resolvedores podem apresentar resultados diferentes. Uma sessão já entregue não é substituída automaticamente. A causa interna do NXDOMAIN intermitente permanece desconhecida.
