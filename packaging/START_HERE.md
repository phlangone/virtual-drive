# VirtualDrive beta.3 — Windows x64

## Comece pela bancada

1. Compare o SHA-256 do ZIP com o arquivo `.sha256` fornecido. Nas Propriedades do ZIP, confirme a procedência antes de executar. No PowerShell, a verificação opcional é `Get-FileHash .\VirtualDrive-v0.1.0-beta.3-windows-x64.zip -Algorithm SHA256`.
2. Extraia todo o ZIP. Abra **VirtualDrive.exe** na pasta extraída, mantendo `_internal` e `tools` ao lado do executável.
3. Abra a **Bancada**. Exercite partida, parada e telemetria. Os perfis locais e a bancada funcionam offline. As preferências ficam no perfil do Windows.
4. Para o Wokwi, pare o motor e aplique **Pronto para TCP** em **Preferências**. Em **Comunicação**, escolha **Modbus TCP**, endereço `127.0.0.1`, Unit ID **1** e uma porta TCP livre, por exemplo **1502**. Clique em **Iniciar servidor**.

## Conecte o Wokwi

1. Em **Comunicação → Integração externa — Wokwi / IoT**, selecione **Cloudflare Quick Tunnel**, defina a duração e clique em **Iniciar sessão**. Confirme o aviso de acesso público autenticado. A seleção do cloudflared pode ficar vazia porque ele já vem incluído.
2. Aguarde **Sessão disponível**. A GUI mostra a etapa e o tempo decorrido, e permite cancelar a busca. Depois da validação inicial, copie a URL e o token para `BRIDGE_URL` e `SESSION_TOKEN` no sketch do LAB06. Mantenha os placeholders no projeto compartilhado.
3. Clique em **Start Simulation** no Wokwi. Acompanhe o ciclo pelo Serial e pelo Diagnóstico do VirtualDrive.
4. Clique em **Encerrar sessão** ao terminar. A sessão expira automaticamente e também termina se o Modbus parar ou se a aplicação for fechada.

O [roteiro do LAB06](https://github.com/phlangone/virtual-drive/tree/main/labs/06-wokwi) contém a montagem do sketch e os valores esperados. O modo **Somente local** permite testar o Bridge em loopback sem internet. O modo Quick Tunnel precisa de conectividade com a Cloudflare.

A validação de certificados no Wokwi permanece em investigação. Caso o handshake falhe, o modo educacional do LAB06 pode ser ativado explicitamente. Ele permite interceptação do token e falsificação do servidor. Use dados fictícios do simulador e credenciais descartáveis de uma sessão curta.

O pacote é portátil e não é assinado digitalmente. Consulte `THIRD_PARTY_NOTICES.md` para a revisão de terceiros. [Feedback](https://github.com/phlangone/virtual-drive/issues)
