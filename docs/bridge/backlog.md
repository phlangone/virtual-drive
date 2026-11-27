# Backlog técnico do Bridge e do LAB06

## P1 — Validação experimental do LAB06

- Compilar no Wokwi Web gratuito e validar a comunicação HTTPS até o VirtualDrive beta.1.
- Usar a stack padrão de `loopTask`. Em um diagnóstico separado, medir a menor folga de stack com `uxTaskGetStackHighWaterMark(nullptr)`, o heap livre com `ESP.getFreeHeap()` e seu mínimo com `ESP.getMinFreeHeap()`. Comparar o heap livre após várias requisições concluídas.
- Confirmar leitura, escrita, giro direto, reversão e parada pelo Monitor Serial e pela GUI.
- Observar estabilidade, latência de conexões novas e reutilizadas, custo das duas FC03 e efeito da velocidade de simulação sobre o watchdog. Investigar separadamente o EOF no modo TLS com validação. Executar o [roteiro do LAB06](../../labs/06-wokwi/README.md) e registrar os resultados.

## P2 — Simplificação do Bridge

- Avaliar FastAPI `HTTPBearer` na extração das credenciais e Starlette `TrustedHostMiddleware` na validação de Host.
- Revisar redundâncias na validação HTTP e JSON.
- Avaliar soluções consolidadas de rate limiting quando reduzirem a complexidade total.
- Preservar os controles de segurança e o gerenciamento de sessão. Revisar separadamente do ensaio do LAB06.

## P2 — Cloudflare Tunnel

- Rever o bloqueio por versão exata do `cloudflared` e avaliar uma política de compatibilidade menos restritiva.
- Preservar a supervisão e o encerramento automático do subprocesso. Revisar separadamente do ensaio do LAB06.
