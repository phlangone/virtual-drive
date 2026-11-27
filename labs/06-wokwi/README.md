# LAB06 — HTTPS com ESP32 no Wokwi Web gratuito

**Referência** v0.1.0-beta.1. **Estado** firmware e roteiro preparados. Ensaio experimental do usuário pendente.

O ESP32 simulado usa HTTPS/JSON com VirtualDriveClient. A Cloudflare termina o TLS e encaminha HTTP ao Bridge. O Bridge converte as operações em Modbus TCP e fala com a beta.1 somente em loopback.

```mermaid
flowchart LR
    A["ESP32 no Wokwi"] -->|HTTPS| B["Cloudflare"]
    B -->|HTTP local| C["Bridge"]
    C -->|Modbus TCP local| D["VirtualDrive beta.1"]
```

Este LAB06 é a alternativa gratuita. O PR #10 tem outro roteiro, com gateway privado. Para este ensaio, use `Wokwi-GUEST`, canal 6 e gateway público padrão. O gateway é monitorado. Use apenas dados fictícios e token descartável do Bridge. [Rede no Wokwi](https://docs.wokwi.com/guides/esp32-wifi#the-public-gateway)

## 1. Preparar o firmware

Requisitos locais para o build reproduzível. Python 3.11, Arduino CLI 1.3.1, core Arduino ESP32 3.3.13 e ArduinoJson 6.21.6. O firmware exige ESP32 clássico, ESP-IDF 5.5.6, Mbed TLS 3.6.7 e somente TLS 1.2. A [evidência do SDK e do ELF](../../docs/bridge/wokwi-validation.md#6-sdk-e-evidências) explica a seleção.

Autorizada a sessão de ensaio, obtenha a URL temporária pelo Bridge e abra o endereço HTTPS num cliente desktop atualizado para inspecionar a cadeia, sem informar o token. Baixe o PEM da **CA raiz** da cadeia efetiva no site oficial do emissor. Confira a identidade e a impressão digital da raiz pela fonte oficial. A cadeia pode variar entre sessões. Um PEM vazio mantém o firmware no diagnóstico local. O preparo aceita somente blocos de certificados públicos.

No Windows PowerShell 5.1 ou 7, execute da raiz do repositório. Use um diretório novo e substitua o caminho do PEM pelo arquivo escolhido.

```powershell
$index = 'https://espressif.github.io/arduino-esp32/package_esp32_index.json'
arduino-cli core update-index --additional-urls $index
arduino-cli core install esp32:esp32@3.3.13 --additional-urls $index
arduino-cli lib install ArduinoJson@6.21.6

$work = Join-Path $env:TEMP ('virtualdrive-lab06-' + [Guid]::NewGuid())
$sketch = Join-Path $work 'sketch'
$fw = Join-Path $work 'fw'
py -3.11 labs/06-wokwi/prepare.py $sketch --ca .\raiz-publica.pem
arduino-cli compile --fqbn esp32:esp32:esp32 --output-dir $fw $sketch
Get-FileHash (Join-Path $fw 'sketch.ino.bin') -Algorithm SHA256
```

O preparo copia os `.cpp/.h` da biblioteca canônica para a mesma pasta de `sketch.ino`. Copia também `diagram.json`, `libraries.txt` e a política do SDK. Gera `root_ca.h` com a CA pública. Os arquivos do laboratório não incluem URL de sessão nem token real.

## 2. Usar o navegador

**Para o ensaio atual, use o firmware local.** O diagnóstico em duas abas rodou sem login, mas o compilador Web reportou Arduino ESP32 3.3.12, ESP-IDF 5.5.5 e Mbed TLS 3.6.6. Essa combinação não atende à política do LAB06.

1. **Fontes editáveis.** Abra um projeto Arduino ESP32 clássico no Wokwi Web. Leve `sketch.ino`, `diagram.json`, `libraries.txt`, `root_ca.h`, `tls_policy.h` e todos os `.cpp/.h` gerados para abas do projeto. Use **New File** no menu de arquivos para criar as abas individuais. `libraries.txt` instala somente ArduinoJson. A biblioteca VirtualDriveClient é compilada como parte do sketch. Inicie o build Web e continue somente se a política passar e o banner informar a revisão do SDK esperada. A compilação Web foi confirmada para um sketch de diagnóstico com um arquivo C++ separado. A compilação de todas as abas do LAB06 com o SDK exigido continua pendente.
2. **Firmware local.** Se o editor ou o SDK Web impedir a primeira opção, abra o [modelo oficial de firmware ESP32](https://wokwi.com/projects/305457271083631168). Use **F1 → Upload Firmware and Start Simulation** e selecione `sketch.ino.bin` gerado no passo 1. A opção do menu e o acionamento do seletor foram observados sem login. O navegador remoto não conseguiu anexar o binário ao seletor, portanto o boot pelo upload precisa ser confirmado no ensaio pelo usuário. Esse caminho usa o SDK local, e editar uma aba só surte efeito após recompilar e recarregar o binário.
3. No Monitor Serial a **115200**, procure o banner `Arduino 3.3.13 | ESP-IDF v5.5.6-436-ga45de8ccca1 | Mbed TLS 3.6.7 | TLS 1.2`. O firmware exige IP `10.10.0.2` do gateway público e relógio sincronizado antes do prompt de URL. Se usar firmware local, envie a linha com LF. No diagnóstico sem login, o modelo compilou e simulou sem salvar o projeto.

## 3. Ensaio com a beta.1

1. Com o motor parado, aplique **Pronto para TCP** na beta.1 e inicie Modbus em `127.0.0.1:1502`, Unit ID 1. Confirme P0403 = 60 Hz, P0313 = 1 e P0806 = 5 s. Mantenha Diagnóstico e gráfico abertos.
2. Aguarde o prompt de URL no Wokwi e inicie uma sessão de laboratório autorizada. Com o Bridge já instalado no ambiente virtual, use o comando abaixo. Se o binário oficial estiver fora do PATH, utilize `--cloudflared-path`, como no [roteiro da 08.4](../../docs/bridge/cloudflare-tunnel.md#8-ensaio-https-opcional-após-autorização-explícita).

   ```powershell
   .\.venv\Scripts\python.exe -m virtualdrive.bridge --tunnel --session-ttl 300
   ```

3. Digite no Monitor Serial a URL HTTPS da sessão inteira, incluindo `/api/v1`. O firmware verifica TLS e exige 401 da API para um token fictício antes de pedir a credencial real. Confirme que esse health não gerou telegrama. Em seguida informe o token temporário. Confira health, P0100 e P0005 antes de comandar. O firmware não ecoa as entradas; o navegador e a área de transferência podem retê-las.
4. Envie `ciclo` uma vez. Confira a sequência abaixo no Monitor Serial e os telegramas no Diagnóstico. O firmware descarta a credencial ao terminar. É possível enviar `sair` no prompt para encerrar antes da partida. Após falha, confira o estado do motor na GUI antes de iniciar outro ensaio.

| Etapa | Operação | Resultado esperado |
| --- | --- | --- |
| Leitura inicial | FC03 de P0100 e P0005 | Valores coerentes com a GUI |
| Rampas | FC06 em P0100 e P0101 e FC03 de confirmação | 50 nos dois registradores |
| Direto, 10 s simulados | FC16 em P0684/P0685 com [23, 4096] | P0681 = +4096 e P0005 = 300 |
| Reverso, 12 s simulados | FC16 com [19, 4096] | P0681 = −4096 e P0005 = 300 |
| Parada, 7 s simulados | FC06 P0684 = 18 | P0681 = 0, P0005 = 0 e bit 8 de P0680 limpo |

5. Numa nova execução autorizada, encerre o túnel com Ctrl+C ou deixe o TTL expirar durante o giro. Observe a ausência de novas transações e a ação do watchdog. Confira que a troca da sessão ou o reset só permite uma nova partida após outro comando `ciclo`. Termine parando a simulação e revogando o token no Bridge.

### Tempo e watchdog

O Serial mostra `millis()` e a duração em tempo simulado das duas leituras de cada amostra. Registre início e fim também no relógio do PC e use os horários do Diagnóstico para medir o maior intervalo real entre telegramas. Cada amostra lê dois grupos e pausa 500 ms simulados. O watchdog mede silêncio no PC, logo 500 ms simulados podem corresponder a mais tempo real. Se houver alarme antes do fim de uma etapa, registre a lacuna e a velocidade de simulação. Só ajuste P0806 após analisar esses dados e registrar o novo valor com margem. Mantenha P0313 = 1 e P0806 maior que zero.

## 4. Testes negativos de TLS, sem token real

- **CA errada.** Gere outro sketch com uma CA pública comprovadamente alheia à cadeia do túnel. Insira somente a URL. Espere rejeição antes de aparecer o prompt de token e confirme ausência de telegramas. Depois volte ao build com a CA correta.
- **Hostname divergente.** Em um sketch de diagnóstico separado, reutilize `tls_policy.h` e `root_ca.h` com a raiz oficial de um endpoint de teste controlado. Após conectar o Wi-Fi e sincronizar o relógio com a função `connectNetwork()` deste laboratório, teste `WiFiClientSecure` com `setCACert(ROOT_CA)` e `connect(host, 443, 3000)`. Primeiro obtenha sucesso no nome coberto pelo SAN. Depois use um nome DNS de teste apontado para o mesmo servidor, fora do SAN, que apresente a mesma cadeia. Espere falha. O diagnóstico termina no handshake, sem requisição HTTP. Um endpoint de teste público como [BadSSL](https://badssl.com/) oferece casos `badssl.com` e `wrong.host.badssl.com`. Confira de antemão a cadeia e o SAN efetivamente apresentados para os dois nomes. Registre sucesso no caso de controle, falha no nome divergente e o SDK do banner. O ensaio TLS real ainda está pendente.

## Registro experimental

Anote o método Web usado, versões, hash do binário, emissor da CA, resultados TLS positivos e negativos, códigos 401/200, RX/TX, telemetria e diferença entre tempos simulado e real. Remova URL e token das evidências. O Quick Tunnel é temporário e o laboratório se destina ao emulador educacional.
