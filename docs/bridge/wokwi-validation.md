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

`root_ca.h` contém raízes da Google Trust Services (R1–R4), Let's Encrypt (ISRG Root X1/X2) e SSL.com (RSA/ECC originais e TLS 2022), famílias de CAs indicadas pela Cloudflare para certificados Universal SSL. O conjunto cobre cadeias usuais, sujeito às escolhas e rotações do provedor. O cliente valida cadeia, validade e hostname antes de enviar o token. Uma rotação para outra raiz exige revisão do conjunto. [CAs da Cloudflare](https://developers.cloudflare.com/ssl/reference/certificate-authorities/)

O [gateway público](https://docs.wokwi.com/guides/esp32-wifi#the-public-gateway) é monitorado e pode introduzir latência. O compilador Web também é um serviço de terceiros que recebe o código com o token. Use credencial descartável de curta duração, um projeto de laboratório com dados fictícios do simulador e revogue a sessão ao encerrar. Mantenha Modbus em loopback e o watchdog ativo. O Quick Tunnel é temporário e a velocidade da simulação pode divergir do relógio usado pelo watchdog.

## Aceitação experimental

Use o roteiro do [LAB06](../../labs/06-wokwi/README.md#executar-o-ciclo). Registre se o build Web concluiu, a leitura inicial, as rampas, os dois sentidos, a parada e o monitoramento posterior. Compare os códigos de função e o intervalo real entre telegramas no Diagnóstico. Use os horários do PC para avaliar o watchdog. Oculte a URL e o token nas evidências.

Se quiser testar os controles de forma separada, encerre o ensaio nominal primeiro:

- **Autenticação e sessão.** O [roteiro PowerShell do Quick Tunnel](cloudflare-tunnel.md#8-ensaio-https-opcional-após-autorização-explícita) testa 401, expiração e token antigo no health, sem gerar comandos de movimento.
- **TLS.** Em outro sketch Web, sem token, use `WiFiClientSecure`, sincronize o relógio e conecte a endpoints controlados com cadeia confiável. Confirme sucesso no nome correto, falha com uma CA sem relação com a cadeia e falha com um hostname fora do SAN que apresente a mesma cadeia. Limite o diagnóstico ao handshake.
- **Perda de comunicação.** Em uma sessão separada, encerre o Bridge durante o giro simulado e observe a ausência de novas transações e a reação do watchdog. Restabeleça o estado inicial na GUI antes de novo ensaio.

A validação ponta a ponta com o Bridge, Quick Tunnel e beta.1 permanece pendente. Na 08.5.1, a biblioteca passou a usar o parser HTTP nativo e documentos JSON no heap. O ensaio com a stack padrão, incluindo medições de memória, está no [backlog técnico](backlog.md).
