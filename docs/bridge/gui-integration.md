# Etapa 08.6 — Integração externa no desktop

A tela **Comunicação** oferece **Integração externa — Wokwi / IoT**. O Bridge é opcional e usa o mesmo servidor HTTP e o mesmo supervisor do Quick Tunnel da [CLI](local-validation.md). A candidata beta.2 inclui o Bridge e o cloudflared no ZIP portátil. No desenvolvimento, instale os extras da GUI e do Bridge e use o cloudflared do PATH ou o seletor nativo. A beta.1 publicada usa a CLI.

## Arquitetura

O `Worker` do desktop executa a simulação, os adaptadores e uma tarefa de integração no loop asyncio da thread proprietária. FastAPI/Uvicorn e PyModbus fazem I/O assíncrono nesse loop. O Bridge conversa por Modbus TCP em loopback, usando a porta obtida do adaptador ativo. Os widgets enviam comandos e recebem estados imutáveis por sinais Qt. O loop gráfico continua processando eventos enquanto o Bridge inicia, revoga ou aguarda o subprocesso.

`BridgeServer` reúne a configuração Uvicorn e a supervisão usada também pela CLI. `BridgeService` coordena uma execução para o desktop e recebe notificações do `SessionManager` e de `QuickTunnel`. O socket HTTP é reservado em loopback antes da inicialização do Uvicorn, para tratar falha de bind sem encerrar o processo gráfico. As dependências opcionais entram apenas ao solicitar uma sessão. Isso mantém um processo de aplicação e, no modo público, somente o subprocesso de túnel já previsto. O [empacotamento da 08.7](../release-process.md) inclui o supervisor e o executável oficial no ZIP.

| Estado | Evento |
| --- | --- |
| Inativo | Nenhuma sessão ou encerramento solicitado concluído |
| Inicializando | Abertura HTTP e, se solicitado, espera pela URL do túnel |
| Bridge local ativo | Servidor HTTP em loopback, com credencial disponível |
| Túnel iniciado | Supervisor detectou a URL. A primeira resposta HTTPS ao cliente confirma a conectividade externa. |
| Encerrando | Sessão revogada e limpeza em andamento |
| Sessão expirada | Prazo absoluto atingido e recursos encerrados |
| Falha | Pré-requisito, endereço, inicialização ou túnel indisponível |

A contagem usa o prazo monotônico da sessão, inclusive durante a inicialização. O token e a URL ficam em memória e podem ser copiados via Qt. O token começa oculto. Trocar idioma reconstrói os widgets a partir do estado atual e trocar tema atualiza o estilo. Encerrar solicita revogação antes de iniciar a limpeza. O worker aguarda a limpeza antes de sinalizar que a janela pode terminar. Parar ou pausar o Modbus também revoga a sessão. O Bridge mantém a política de erros Modbus e o comportamento de escritas incertas da [API v1](api-v1.md).

## Validação manual

1. Na branch de desenvolvimento, instale os extras e inicie o desktop. Veja [instalação do cloudflared](cloudflare-tunnel.md) para o modo Quick Tunnel.

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -e ".[gui,bridge]"
   .\.venv\Scripts\python.exe -m virtualdrive.app
   ```

2. Com o motor parado, aplique **Pronto para TCP** em Preferências. Em Comunicação, inicie Modbus TCP em `127.0.0.1` com Unit ID 1. Pode usar uma porta TCP livre. A seção Integração externa mostra o endereço e a porta efetivos.
3. Selecione **Somente local**. Use a porta HTTP 8080 ou outra livre e inicie a sessão. Verifique a URL, o contador, os botões de cópia e o token oculto. Em um cliente local, faça um GET de `/api/v1/health` com o cabeçalho `Authorization: Bearer <token>`. Espere HTTP 200, e 401 sem credencial. Use o [roteiro de diagnóstico local](local-validation.md) se precisar inspecionar a API.
4. Troque idioma e tema. O token, a URL e o prazo da mesma sessão devem continuar válidos. Encerre pela GUI. A URL local deve parar de responder e o Modbus TCP deve continuar ativo. Abra uma sessão nova e confira que o token anterior recebe 401 na sessão nova.
5. Para o [LAB06](../../labs/06-wokwi/README.md), escolha **Cloudflare Quick Tunnel** e confirme o aviso. Se preciso, selecione o executável no diálogo nativo. Copie a URL com `/api/v1` e o token para o sketch. Use a primeira leitura autenticada no Wokwi para confirmar o acesso HTTPS.
6. Em sessões separadas, use um prazo curto para observar **Sessão expirada**, pare o servidor TCP e feche a janela com um túnel ativo. Confira que as credenciais somem, o HTTP encerra e o cloudflared iniciado pela aplicação termina. Ao encerrar apenas o Bridge, a perda de comunicação do motor depende do watchdog configurado no simulador.

## Testes automatizados

Os testes Qt offscreen usam o worker real, HTTP e Modbus TCP em loopback. Eles verificam estado, credencial, expiração, falhas, encerramento, duplicidade, idioma, tema e funcionamento sem extras. O supervisor usa subprocessos locais de teste para simular o cloudflared no CI. O teste com um túnel público é um ensaio manual separado.


## Aprovação funcional da 08.6

O usuário confirmou a abertura da GUI, Bridge local, cópia de URL e token e troca de idioma e tema durante a sessão. Também confirmou a abertura do Quick Tunnel pela GUI, o ciclo completo no Wokwi e desempenho semelhante ao da revisão 08.5.2. Encerramento manual, expiração, interrupção ao parar ou pausar Modbus e fechamento sem processos órfãos foram validados. A avaliação visual e de usabilidade foi aprovada.

A validação acima se refere à 08.6. A aceitação do ZIP Windows x64 da 08.7, incluindo a execução em uma instalação limpa, é uma etapa separada. [Validação do pacote](../release-process.md#aceitação-manual-da-beta2)
