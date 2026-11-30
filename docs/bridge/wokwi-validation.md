# Etapa 08.5 — Validação com Wokwi Web gratuito

O [LAB06](../../labs/06-wokwi/README.md) reproduz o ciclo do [LAB05](../../labs/05-modbus-tcp/README.md) com o ESP32 simulado, a VirtualDriveClient, HTTPS via Quick Tunnel e o VirtualDrive v0.1.0-beta.1. O Bridge continua responsável pela autenticação, validade da sessão, permissões da API e conversão para Modbus TCP em loopback. [Cloudflare Quick Tunnel](cloudflare-tunnel.md) · [Sessões](security-sessions.md) · [API v1](api-v1.md)

## Distribuição e fluxo do firmware

Use o projeto Arduino ESP32 no navegador e compile com **Start Simulation**. As fontes `.cpp` e `.h` entram como abas comuns do sketch e são compiladas junto dele. `libraries.txt` fixa ArduinoJson em 6.21.6. O script opcional `prepare.py` reúne os arquivos do laboratório e copia as fontes canônicas da biblioteca byte a byte. A compilação por Arduino CLI é uma verificação interna do CI.

O conjunto completo de arquivos foi importado num projeto temporário do Wokwi Web sem login. O compilador da fila gratuita concluiu o build e o Monitor Serial exibiu a mensagem pedindo `BRIDGE_URL` e `SESSION_TOKEN`, conforme esperado com os placeholders. Esse teste verificou importação, compilação e inicialização até a configuração.

O aluno altera apenas `BRIDGE_URL` e `SESSION_TOKEN`. O sketch conecta ao Wi-Fi, sincroniza o relógio, executa health autenticado e lê os primeiros registradores antes de escrever. A sequência de rampas, giro direto, reversão e parada roda uma vez por inicialização. Em seguida, só há leituras enquanto a comunicação funcionar. Se uma operação falhar, o sketch interrompe a sequência. Uma escrita sem resposta pode ter sido aplicada. Verifique a GUI antes de reiniciar.

## TLS e riscos residuais

O sketch usa o SDK fornecido pelo Wokwi. O teste Web anterior em um projeto Arduino com uma unidade C++ adicional observou Arduino ESP32 3.3.12, ESP-IDF 5.5.5 e Mbed TLS 3.6.6. Nesse build de ESP32 clássico, o TLS 1.3 estava ausente. Essas versões descrevem a observação, pois o provedor pode atualizar a configuração ou o SDK.

| Aviso | Aplicabilidade ao laboratório |
| --- | --- |
| [CVE-2026-49300](https://mbed-tls.readthedocs.io/en/latest/security-advisories/mbedtls-security-advisory-2026-07-x509-ca-bit-forgery-invalid-basicconstraints/) | A versão Web observada está no intervalo afetado. O cenário descrito depende de uma CA incorretamente marcada e de como ela entra na confiança da aplicação. O sketch usa um conjunto fixo de raízes públicas e não recebe âncoras de confiança vindas do túnel ou de formulários. O risco residual inclui certificados malformados emitidos por uma CA confiável. |
| [CVE-2026-115490](https://mbed-tls.readthedocs.io/en/latest/security-advisories/mbedtls-security-advisory-2026-11-tls-version-confusion/) | O cenário do aviso requer que o cliente ofereça TLS 1.2 e 1.3 no mesmo handshake. O TLS 1.3 estava ausente no build Web inspecionado, o que atende à mitigação indicada pelo mantenedor. Se o Wokwi passar a oferecer as duas versões, reavalie esse aviso com o SDK então disponível. |

`root_ca.h` contém raízes da Google Trust Services (R1–R4), Let's Encrypt (ISRG Root X1/X2) e SSL.com (RSA/ECC originais e TLS 2022), famílias de CAs indicadas pela Cloudflare para certificados Universal SSL. O conjunto cobre cadeias usuais, sujeito às escolhas e rotações do provedor. No modo padrão, o cliente valida cadeia, validade e hostname antes de enviar o token. Uma rotação para outra raiz exige revisão do conjunto. [CAs da Cloudflare](https://developers.cloudflare.com/ssl/reference/certificate-authorities/)

O [gateway público](https://docs.wokwi.com/guides/esp32-wifi#the-public-gateway) é monitorado e pode introduzir latência. O compilador Web também é um serviço de terceiros que recebe o código com o token. Use credencial descartável de curta duração, um projeto de laboratório com dados fictícios do simulador e revogue a sessão ao encerrar. Mantenha Modbus em loopback e o watchdog ativo. O Quick Tunnel é temporário e a velocidade da simulação pode divergir do relógio usado pelo watchdog.

## Revisão 08.5.2 — Conexões e coleta

O ensaio anterior do usuário confirmou Wi-Fi, NTP, HTTPS com verificação de identidade desativada e respostas HTTP 200 e 401. Na configuração com validação houve falha de handshake. O usuário aprovou posteriormente o funcionamento do ciclo completo no modo educacional.

1. Use `SHOW_REQUEST_TIMING = true` e mantenha as duas leituras por amostra. Registre o primeiro health com o campo “conexão nova”, as duas FC03 de telemetria e as escritas FC06/FC16. Separe os tempos das conexões novas e reutilizadas. O Serial também indica `chunked` ou `Content-Length`. Se nenhuma for reutilizada, confira o framing e o fechamento na conexão **ESP32 ↔ borda Cloudflare**. O keep-alive desse trecho é independente da conexão entre Cloudflare e Bridge.
2. Capture os horários reais das mensagens do Serial e dos telegramas no Diagnóstico do VirtualDrive. Compare o tempo entre a intenção do comando e seu telegrama, a soma dos tempos simulados das duas FC03 e o maior intervalo real entre telegramas. A velocidade exibida no Wokwi ajuda a explicar a diferença. Preserve o P0806 durante a primeira comparação.
3. Valide a sequência de giro direto, reversão e parada com a stack padrão. Se uma escrita ficar sem confirmação, observe o estado antes de reiniciar. O cliente só reconecta na próxima operação solicitada.

### Evidência disponível

Em um teste HTTPS local em loopback, a biblioteca usou o `HTTPClient` do core 3.3.13 sobre um adaptador de socket OpenSSL com validação de certificado e hostname. O servidor contou as conexões TLS aceitas. Cada rodada fez as mesmas cinco leituras, com `TCP_NODELAY` dos dois lados.

| Resposta do servidor | Conexões TLS aceitas | Primeira leitura | Leituras seguintes |
| --- | ---: | ---: | --- |
| `Content-Length`, keep-alive, fechamento após a terceira leitura | 2 | 14 ms | 11, 10, 12 e 10 ms. Apenas a quarta abriu nova conexão. |
| `Content-Length`, `Connection: close` em cada resposta | 5 | 14 ms | 12, 12, 11 e 12 ms. Todas abriram nova conexão. |

A negociação medida no servidor local ficou entre 1,3 e 4,3 ms. O teste confirma reutilização e reconexão, mas a pequena diferença de latência local não estima o ganho no Wokwi. O custo real das duas FC03 e o intervalo entre telegramas na beta.1 ainda precisam ser medidos.

### Investigação separada do EOF TLS

`-29312` (`-0x7280`, `MBEDTLS_ERR_SSL_CONN_EOF`) indica que o transporte chegou ao fim durante a negociação. Registre o código TLS junto ao erro nativo do HTTPClient, ao tempo simulado e à versão do SDK. O EOF por si só não identifica uma CA ausente. Um certificado incorreto, uma cadeia diferente, um encerramento no gateway e limites de tempo precisam ser testados separadamente.

- Com a sessão ativa, teste primeiro o hostname exato e o relógio. Em um cliente desktop atualizado, observe a cadeia recebida na mesma URL, sem token de diagnóstico. Quando OpenSSL estiver disponível, use `openssl s_client -connect HOST:443 -servername HOST -verify_hostname HOST -showcerts -verify_return_error -tls1_2`, onde `HOST` é o hostname do túnel.
- Compare no Wokwi a raiz oficial da cadeia observada com o conjunto de raízes do LAB06. Registre o resultado de um handshake isolado, sem token, tanto com o endpoint do túnel quanto com um endpoint de controle de cadeia conhecida. Preserve a configuração TLS 10/60/30 do cliente.
- Para concluir a avaliação funcional, use o opt-in explícito do laboratório em uma sessão separada com token descartável. Sem autenticação do servidor, um intermediário pode interceptar os dados e usar o token. Encerre a sessão ao terminar.

## Aprovação funcional da 08.5

Após a revisão 08.5.2, o usuário confirmou a compilação nativa no Wokwi Web gratuito, o funcionamento da VirtualDriveClient e o HTTPS em modo educacional sem autenticação da identidade do servidor. Confirmou reutilização de conexões, redução perceptível da latência, ciclo experimental completo, monitoramento contínuo e ação do watchdog após encerrar o Bridge.

O usuário observou aproximadamente **512 ms simulados por requisição**. O número é uma observação no relógio do simulador. As medições formais de latência em tempo real, memória e a investigação do EOF no TLS com validação ficam no backlog.

## Roteiro de repetição

Use o roteiro do [LAB06](../../labs/06-wokwi/README.md#executar-o-ciclo). Registre se o build Web concluiu, a leitura inicial, as rampas, os dois sentidos, a parada e o monitoramento posterior. Compare os códigos de função e o intervalo real entre telegramas no Diagnóstico. Use os horários do PC para avaliar o watchdog. Oculte a URL e o token nas evidências.

Se quiser testar os controles de forma separada, encerre o ensaio nominal primeiro:

- **Autenticação e sessão.** O [roteiro PowerShell do Quick Tunnel](cloudflare-tunnel.md#8-ensaio-https-opcional-após-autorização-explícita) testa 401, expiração e token antigo no health, sem gerar comandos de movimento.
- **TLS.** Em outro sketch Web, sem token, use `WiFiClientSecure`, sincronize o relógio e conecte a endpoints controlados com cadeia confiável. Confirme sucesso no nome correto, falha com uma CA sem relação com a cadeia e falha com um hostname fora do SAN que apresente a mesma cadeia. Limite o diagnóstico ao handshake.
- **Perda de comunicação.** Em uma sessão separada, encerre o Bridge durante o giro simulado e observe a ausência de novas transações e a reação do watchdog. Restabeleça o estado inicial na GUI antes de novo ensaio.

A [Etapa 08.6](gui-integration.md) oferece a GUI como alternativa para iniciar e encerrar a sessão. As medições detalhadas da stack padrão e do heap estão no [backlog técnico](backlog.md).
