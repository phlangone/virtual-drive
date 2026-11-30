# LAB06 — HTTPS com ESP32 no Wokwi Web gratuito

O mesmo ciclo do [LAB05](../05-modbus-tcp/README.md) roda no ESP32 simulado. O sketch usa a VirtualDriveClient para enviar HTTPS/JSON. A Cloudflare entrega as requisições ao Bridge, que as converte em Modbus TCP para o VirtualDrive no próprio PC.

```mermaid
flowchart LR
    A["ESP32 no Wokwi"] -->|HTTPS| B["Cloudflare"]
    B -->|HTTP local| C["Bridge"]
    C -->|Modbus TCP local| D["VirtualDrive"]
```

## Montar o projeto no Wokwi

Esta preparação é feita uma vez. Abra o [modelo Arduino ESP32](https://wokwi.com/projects/new/esp32) no navegador. Substitua o conteúdo das abas `sketch.ino` e `diagram.json` pelos arquivos do LAB06. Para adicionar as outras abas de uma vez, use **Upload file(s)...** no menu de arquivos e selecione as fontes abaixo. Você também pode criar as abas com **New file...** e colar o conteúdo.

| Abas | Origem |
| --- | --- |
| `sketch.ino`, `diagram.json`, `root_ca.h` | Arquivos desta pasta |
| `libraries.txt` | Arquivo desta pasta. Se necessário, crie a aba adicionando ArduinoJson pelo **Library Manager** e deixe a linha `ArduinoJson@6.21.6`. |
| `VirtualDriveClient.h`, `VirtualDriveClient.cpp` | Copie o conteúdo dos [arquivos da biblioteca](../../libraries/VirtualDriveClient/src), mantendo os nomes. |

Se preferir reunir os arquivos numa pasta antes de copiar, execute da raiz do repositório `python labs/06-wokwi/prepare.py caminho/novo`. Também é possível copiar cada arquivo diretamente do GitHub. O Wokwi faz toda a compilação ao iniciar a simulação. A fila gratuita pode demorar. Faça a primeira compilação com os placeholders para testar a montagem antes de iniciar o túnel. O projeto usa a rede `Wokwi-GUEST` e o gateway público padrão. [Bibliotecas no Wokwi](https://docs.wokwi.com/guides/libraries) · [Rede do ESP32](https://docs.wokwi.com/guides/esp32-wifi)

Se você já montou o LAB06, substitua o sketch e as duas abas da biblioteca pela versão atual e remova `Esp32Transport.cpp`, `HttpTransport.cpp` e `HttpTransport.h`. Deixe a stack padrão do ESP32. Se você adicionou `SET_LOOP_TASK_STACK_SIZE()` no sketch local, retire essa linha para o novo ensaio.

## Executar o ciclo

1. Abra o VirtualDrive com o motor parado. Use o ZIP candidato da beta.2 para o fluxo pela GUI. A beta.1 publicada pode ser usada com a CLI. Aplique **Pronto para TCP** e inicie o servidor em `127.0.0.1:1502`, Unit ID 1. Confira P0403 = 60 Hz, P0313 = 1 e ajuste P0806 para 20 s como ponto de partida para o Wokwi. Abra o Diagnóstico e o gráfico. [Preparação da beta.1](../../docs/bridge/local-validation.md)
2. Na candidata beta.2 ou na [versão de desenvolvimento com a GUI](../../docs/bridge/gui-integration.md), abra **Comunicação → Integração externa — Wokwi / IoT**, escolha **Cloudflare Quick Tunnel** e inicie a sessão. Copie a URL e o token ao aparecer **Túnel iniciado**. Na distribuição portátil, o cloudflared é localizado automaticamente. Confirme o alcance HTTPS pela primeira leitura no Wokwi. Na beta.1 publicada, use a alternativa pela CLI abaixo.
   
   Com o Bridge instalado e o executável oficial `cloudflared` no PATH, inicie a sessão no PowerShell 5.1 ou 7. A sessão de 15 min dá margem para a fila do Wokwi. Se o executável estiver fora do PATH, acrescente `--cloudflared-path` com o caminho do executável. [Instalação do Quick Tunnel](../../docs/bridge/cloudflare-tunnel.md)
   
   ```powershell
   .\.venv\Scripts\python.exe -m virtualdrive.bridge --tunnel --session-ttl 900
   ```

3. No topo de `sketch.ino` edite `BRIDGE_URL` com a URL HTTPS completa que o Bridge exibiu, incluindo `/api/v1`, e `SESSION_TOKEN` com o token temporário. Use apenas dados fictícios do simulador. Mantenha a edição com o token válida apenas durante o ensaio e evite salvar, publicar ou compartilhar o projeto com credenciais.
4. Clique em **Start Simulation**. No Monitor Serial (115200), acompanhe Wi-Fi, conexão HTTPS e a leitura inicial. Após a leitura, o ciclo inicia automaticamente, uma vez por execução. Compare a telemetria com a GUI e com os telegramas no Diagnóstico.

| Etapa | Operação pelo Bridge | Resultado esperado |
| --- | --- | --- |
| Leitura inicial | FC03 em P0100 e P0005 | Valores coerentes com a GUI |
| Rampas | FC06 em P0100 e P0101, seguido de FC03 | 50 nos dois registradores, equivalentes a 5 s |
| Giro direto por 10 s simulados | FC16 em P0684/P0685 com `[23, 4096]` | P0681 = +4096, P0005 = 30,0 Hz e bit 8 de P0680 ativo |
| Giro reverso por 12 s simulados | FC16 com `[19, 4096]` | P0681 = −4096, P0005 = 30,0 Hz e bit 8 de P0680 ativo |
| Parada por rampa e observação por 7 s simulados | FC06 em P0684 com `18` | P0681 = 0, P0005 = 0 Hz e bit 8 de P0680 limpo |

5. Após a parada, o sketch continua lendo status, velocidade e frequência. Termine com **Stop Simulation** e use **Encerrar sessão** na GUI ou **Ctrl+C** na CLI para invalidar a sessão. Restaure os placeholders antes de salvar ou compartilhar. Reiniciar a simulação com uma sessão válida inicia outro ensaio. Confira antes se o motor está parado.

## Quando algo falhar

- Um erro encerra o ensaio sem repetir escritas. Se aparecer **Escrita sem confirmação**, confira o estado e o Diagnóstico da GUI antes de reiniciar. Para HTTP 401, confira o token e o prazo da sessão. Se aparecer `tipo=4`, o cliente atingiu um timeout. Para falha sem código HTTP, anote os campos HTTPClient e TLS e confira a conexão, o relógio, a URL e a disponibilidade do túnel.
- O watchdog conta tempo no PC. O sketch espera 500 ms **simulados** entre amostras e faz duas leituras por amostra. A 5% de velocidade, 500 ms simulados levam cerca de 10 s reais, além da latência de rede. Se o watchdog atuar, confira no Diagnóstico a maior lacuna em tempo real entre telegramas. Se precisar de margem, ajuste P0806 acima da lacuna medida, registre o valor e repita com o motor parado. Mantenha P0313 = 1 e P0806 positivo.
- As raízes públicas já estão em `root_ca.h`. O ESP32 verifica o certificado e o hostname do túnel por padrão. Se o provedor trocar para uma cadeia fora do conjunto, a conexão falhará e as raízes devem ser revisadas no repositório. [Google Trust Services](https://pki.goog/repository/) · [Let's Encrypt](https://letsencrypt.org/certificates/) · [SSL.com](https://www.ssl.com/repository/)

### Diagnóstico opcional

- Use `SHOW_REQUEST_TIMING = true` para ver a duração simulada e o reaproveitamento por operação. Compare o primeiro health, cada leitura da amostra e as escritas com o horário real do Diagnóstico do VirtualDrive.
- Se você precisar isolar uma falha de handshake, use uma nova sessão de teste e altere `INSECURE_TLS_FOR_WOKWI` para `true`. Esse modo mantém a criptografia, mas permite que um intermediário se passe pelo servidor e obtenha o token. Use apenas dados fictícios e token descartável do simulador. Revogue a sessão ao terminar e restaure `false`. O modo padrão não muda sozinho.
- Mantenha o watchdog usado na primeira coleta. Meça o intervalo real entre telegramas antes de ajustar P0806.

O [roteiro complementar](../../docs/bridge/wokwi-validation.md) registra os riscos do SDK Web e os diagnósticos separados. O ensaio funcional da 08.5.2 com Wokwi Web, Quick Tunnel e beta.1 foi aprovado pelo usuário no modo educacional. A abertura do túnel pela GUI e o ciclo completo no Wokwi foram aprovados pelo usuário na 08.6. O ensaio do executável extraído da beta.2 está no [roteiro de aceitação](../../docs/release-process.md#aceitação-manual-da-beta2).
