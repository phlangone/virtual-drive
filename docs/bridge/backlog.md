# Backlog técnico do Bridge e do LAB06

## P1 — Diagnóstico complementar do LAB06

A validação funcional da 08.5.2 foi aprovada no Wokwi Web gratuito em modo educacional. [Registro](wokwi-validation.md#aprovação-funcional-da-085)
- Usar a stack padrão de `loopTask`. Em um diagnóstico separado, medir a menor folga de stack com `uxTaskGetStackHighWaterMark(nullptr)`, o heap livre com `ESP.getFreeHeap()` e seu mínimo com `ESP.getMinFreeHeap()`. Comparar o heap livre após várias requisições concluídas.
- Observar estabilidade, latência de conexões novas e reutilizadas, custo das duas FC03 e efeito da velocidade de simulação sobre o watchdog. Investigar separadamente o EOF no modo TLS com validação. Executar o [roteiro do LAB06](../../labs/06-wokwi/README.md) e registrar os resultados.

## P2 — Simplificação do Bridge

- Avaliar FastAPI `HTTPBearer` na extração das credenciais e Starlette `TrustedHostMiddleware` na validação de Host.
- Revisar redundâncias na validação HTTP e JSON.
- Avaliar soluções consolidadas de rate limiting quando reduzirem a complexidade total.
- Preservar os controles de segurança e o gerenciamento de sessão. Revisar separadamente do ensaio do LAB06.

## P2 — Cloudflare Tunnel

- Rever o bloqueio por versão exata do `cloudflared` e avaliar uma política de compatibilidade menos restritiva.
- Preservar a supervisão e o encerramento automático do subprocesso. Revisar separadamente do ensaio do LAB06.


## Etapa 08.7 — Aceitação da candidata beta.2

- Revisar as obrigações de redistribuição, validar o ZIP em Windows x64 limpo e registrar a aprovação antes da publicação.

## Backlog estratégico — VirtualDrive Cloud

- Avaliar instâncias individuais com interface hospedada e API de integração por instância.
- Reutilizar o núcleo do simulador desktop na evolução para a nuvem.
