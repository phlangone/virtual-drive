# Diagnóstico de conectividade (opcional)

No projeto Wokwi do [LAB06](../README.md), substitua temporariamente apenas o conteúdo de sketch.ino por diagnostics.ino. Mantenha as abas da biblioteca, root_ca.h e ArduinoJson 6.21.6.

Use o motor parado e uma sessão descartável. O sketch consulta health e P0005 sem escrever registradores. A saída Serial informa erro HTTPClient, TLS, status HTTP, código do Bridge, duração simulada, reaproveitamento e framing. Compare os tempos novos e reutilizados com o relógio do PC e a velocidade exibida pelo Wokwi.

Comece com validação TLS. Para isolar o EOF observado no Wokwi, ative explicitamente INSECURE_TLS_FOR_WOKWI somente com dados fictícios; não há autenticação do servidor nesse modo. Não compartilhe o token. Encerre a sessão ao terminar e restaure o sketch didático e os placeholders.

O código -29312 indica encerramento da conexão durante TLS, não identifica por si só um problema de CA. Consulte [segurança](../../../docs/bridge/security.md). O health não alimenta o watchdog; as leituras Modbus podem fazê-lo.
