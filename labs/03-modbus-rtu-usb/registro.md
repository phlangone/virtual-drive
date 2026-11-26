# Registro de execução — LAB03

**Estado:** validação qualitativa confirmada pelo usuário em 26/11/2026 para o firmware do commit `242bc11` com a biblioteca modbus-esp8266. A refatoração didática aprovada posteriormente ainda requer compilação e novo ensaio.

| Campo | Registro |
| --- | --- |
| Release | v0.1.0-beta.1 |
| Data | 26/11/2026 (confirmação) |
| Placa ESP32 / conversor USB | |
| Core Arduino ESP32 | |
| Biblioteca modbus-esp8266 | 4.1.0 (referência) |
| Porta COM | |
| Configuração RTU | 1 / 19200 / 8E1 |

| Ensaio | Esperado | Observado / evidência |
| --- | --- | --- |
| E01 | FC03 P0100 | |
| E02 | FC06, rampas = 5 s | |
| E03 | +30 Hz, P0681 = 4096 | |
| E04 | −30 Hz, P0681 = −4096 | |
| E05 | Parada, frequência zero | |

**Conclusão:** funcionamento do firmware anterior aprovado pelo usuário, sem divergências funcionais relatadas. Medições individuais não fornecidas. A nova organização do código foi aprovada, mas sua execução ainda precisa ser confirmada.

## Feedback

- Desvios:
- Sugestões: melhorar a organização didática do firmware, com seções em comentários `/** ... */`, aplicação principal no início e funções agrupadas por responsabilidade. Refatoração incorporada neste PR.
- Issues:
