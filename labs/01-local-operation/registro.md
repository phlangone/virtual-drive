# Registro de execução — LAB01

**Estado:** aprovado qualitativamente pelo usuário em 25/11/2026. O usuário confirmou que está tudo certo, sem preencher a ficha de medições. Não há valores observados, capturas ou validação quantitativa individual registrados.

| Campo | Registro |
| --- | --- |
| Versão | v0.1.0-beta.1 |
| Data | 25/11/2026 (confirmação) |
| Sistema operacional | |
| Resolução da tela | |
| Executável obtido da release? | |
| Python instalado na máquina? | |

## Medições

| Ensaio | Grandeza | Esperado | Observado |
| --- | --- | --- | --- |
| E01 | Aceleração com P0100 = 10 s | 4,55 s | |
| E01 | Desaceleração com P0101 = 10 s | 4,55 s | |
| E01 | Aceleração com P0100 = 5 s | 2,27 s | |
| E01 | Desaceleração com P0101 = 5 s | 2,27 s | |
| E02 | Corrente / rotação a 0% | 1,40 A / 900 rpm | |
| E02 | Corrente / rotação a 50% | 2,13 A / 880 rpm | |
| E02 | Corrente / rotação a 100% | 3,50 A / 860 rpm | |
| E02 | Tensão de saída a 30 Hz | 110 V | |
| E03 | Frequência em reversão | −30 Hz | |
| E03 | Frequência JOG | 5 Hz | |
| E04 | Frequência limitada | 40 Hz | |
| E05 | P0049 após injeção | 70 | |
| E05 | P0049 após reset com causa ativa | 70 | |
| E05 | P0049/P0050 após remover causa e reset | 0 / 70 | |

## Aceitação

| Ensaio | Situação | Evidência / issue |
| --- | --- | --- |
| E01 — Rampas e gráfico | Sem divergência relatada na avaliação global | Sem evidência individual registrada |
| E02 — Telemetria e carga | Sem divergência relatada na avaliação global | Sem evidência individual registrada |
| E03 — Reversão e JOG | Sem divergência relatada na avaliação global | Sem evidência individual registrada |
| E04 — Limites e permissões | Sem divergência relatada na avaliação global | Sem evidência individual registrada |
| E05 — Falha e reset | Sem divergência relatada na avaliação global | Sem evidência individual registrada |

## Observações

- Usabilidade e legibilidade:
- Desvios do comportamento esperado: nenhum relatado.
- Sugestões de melhoria:
- Problemas impeditivos: nenhum relatado.

**Conclusão:** aceitação qualitativa global confirmada pelo usuário. Nenhum problema relatado; resultados numéricos e condições de ensaio não documentados. Não equivale à validação física do inversor.
