# Segurança do Bridge

O Bridge é destinado exclusivamente ao simulador educacional. Não conecte o serviço a um inversor físico ou a uma rede de produção.

## Sessões e rede

- HTTP e destino Modbus em 127.0.0.1. Unit ID 1 e identidade FC43 verificada; essa identificação não é autenticação criptográfica.
- Token aleatório de 256 bits, comparação em tempo constante e TTL absoluto monotônico (7200 s por padrão, 10–28800 s na CLI). O token não é persistido pela aplicação nem enviado em URL. Quem o obtém pode executar as operações autorizadas durante a validade.
- Revogação precede a limpeza dos recursos. A autorização é revalidada antes do PDU; uma troca já transmitida pode terminar. Não há reenvio automático. Uma escrita sem confirmação pode ter sido aplicada.
- Durante a preparação do túnel, a autenticação aceita apenas uma credencial de sonda por tentativa, restrita a `GET /api/v1/health`. Ela é descartada antes de encerrar o filho ou liberar o token da sessão. O prazo útil começa depois da confirmação de alcance.
- O Quick Tunnel só é aberto por ação explícita. A Cloudflare termina o TLS público e integra a fronteira de confiança. A URL não é estável e não há SLA. O agente é iniciado com origem/Host em loopback, configuração isolada e atualização automática desabilitada.
- Em encerramento abrupto do sistema, confira se o processo cloudflared do teste terminou. O watchdog controla a reação do motor; não é função de segurança industrial.

## Limites de requisição

| Camada | Controle |
| --- | --- |
| Uvicorn/h11 | Limiar de concorrência 32, backlog 32, keep-alive ocioso 2 s, shutdown gracioso 8 s, evento incompleto 8 KiB |
| ASGI | Peer/Host locais, até 64 cabeçalhos e 8 KiB agregados, corpo efetivo até 4 KiB em 1 s; rejeição de framing/JSON ambíguo e compressão |
| Aplicação | 10 req/s, burst 20 por grupo (sessão e rejeições), até 8 requisições autenticadas ativas |
| Modbus | Uma troca ativa, admissão até 250 ms, I/O de 2 s, escopo de escrita restrito |

Esses controles reduzem abuso, mas não garantem proteção contra DDoS ou toda forma de slowloris. Erros de transporte podem não seguir o envelope da API. O h11 pode consolidar cabeçalhos Content-Length idênticos antes do ASGI. Consulte [Uvicorn](https://uvicorn.dev/server-behavior/).

## TLS e Wokwi

A VirtualDriveClient valida CA e hostname por padrão; mantenha o relógio sincronizado. As raízes fornecidas no LAB06 cobrem cadeias públicas usuais, sujeitas à rotação do provedor. O modo autenticado no Wokwi apresentou EOF TLS (-29312); a causa permanece em investigação. O modo educacional é uma opção explícita, sem fallback automático: mantém criptografia, mas **não autentica o servidor**. Um intermediário pode interceptar o token e falsificar a resposta.

Use somente dados fictícios, token descartável, sessão curta e revogação ao terminar. O gateway público e o compilador Web são serviços de terceiros e podem ter acesso às credenciais. Não salve, publique ou compartilhe projetos, logs ou capturas contendo token. Não use o modo sem validação em produção.

A compilação de referência usa Arduino ESP32 3.3.13 e ArduinoJson 6.21.6. O SDK do Wokwi pode variar; o build observado 3.3.12 / ESP-IDF 5.5.5 / Mbed TLS 3.6.6 não oferecia TLS 1.3 no ESP32 clássico. Reavalie [avisos do SDK](https://github.com/espressif/arduino-esp32/security/advisories), [CVE-2026-49300](https://mbed-tls.readthedocs.io/en/latest/security-advisories/mbedtls-security-advisory-2026-07-x509-ca-bit-forgery-invalid-basicconstraints/) e [CVE-2026-115490](https://mbed-tls.readthedocs.io/en/latest/security-advisories/mbedtls-security-advisory-2026-11-tls-version-confusion/) conforme a versão e configuração efetivas. A auditoria de dependências não substitui análise de risco. Não há garantia de segurança externa.

A biblioteca reaproveita conexões com Content-Length e encerra conexões com resposta chunked. O relógio do ESP32 simulado pode divergir do PC; preserve o watchdog e investigue lacunas reais entre telegramas. As medições detalhadas de memória/desempenho e a validação TLS ponta a ponta continuam pendentes.

## Referências

[Cloudflare Quick Tunnels](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/) · [CAs da Cloudflare](https://developers.cloudflare.com/ssl/reference/certificate-authorities/) · [Rede Wokwi](https://docs.wokwi.com/guides/esp32-wifi) · [API](api-v1.md) · [Relato de vulnerabilidades](../../SECURITY.md)
