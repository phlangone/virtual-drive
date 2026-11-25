# Laboratório 02 — Entradas e saídas virtuais

**Versão:** v0.1.0-beta.1 · **Estado:** validação confirmada pelo usuário  
**Duração estimada:** 15–20 minutos.

## Objetivo

Comandar o inversor pelos terminais digitais e analógicos, interpretar palavras de estado, verificar condicionamento de sinais e alterar funções de I/O por parametrização. Não é necessário hardware físico nem servidor Modbus.

## Preparação

Execute o [VirtualDrive beta.1](https://github.com/phlangone/virtual-drive/releases/tag/v0.1.0-beta.1). Com motor e servidor parados, aplique **Pronto para DIO/AIO** em Preferências. Volte à Bancada e confirme REM, entradas inativas, carga de 50%, alimentação de 220 V e saída de frequência zero. A IHM não deve permitir gira/para, direção, referência, JOG ou troca LOC/REM; RESET continua disponível. Use a janela de 30 s no gráfico.

```mermaid
flowchart LR
    DI["DI1–DI4"] --> D["Inversor virtual"]
    AI["AI1: tensão ou corrente"] --> D
    D --> M["Motor virtual"]
    D --> DO["DO1–DO2"]
    D --> AO["AO1: tensão ou corrente"]
```

O perfil define as funções abaixo. Os rótulos da bancada são neutros; passe o mouse sobre cada terminal para consultar a função ativa.

| Parâmetro | Valor | Função |
| --- | ---: | --- |
| P0220 | 1 | Sempre remoto |
| P0222 | 1 | Referência remota AI1 |
| P0226 | 4 | Sentido por DI |
| P0227 | 1 | Gira/para por DI |
| P0228 | 2 | JOG por DI |
| P0105 | 0 | Primeira rampa |
| P0263 | 1 | DI1 gira/para |
| P0264 | 8 | DI2 sentido (ON horário) |
| P0265 | 20 | DI3 reset |
| P0266 | 10 | DI4 JOG |
| P0275 | 13 | DO1 sem falha |
| P0276 | 2 | DO2 frequência > Fx |
| P0231 | 0 | AI1 referência |
| P0233 | 0 | AI1 normal 0–10 V / 0–20 mA |
| P0251 | 2 | AO1 frequência |
| P0253 | 0 | AO1 0–10 V |

P0133 = 3 Hz, P0134 = 66 Hz; P0100/P0101 = 10 s; P0287 = 0,5 Hz, P0288 = 3 Hz. Ganhos AI/AO unitários, offset AI zero e filtro zero.

## E01 — Comando digital e palavras de estado

1. Ajuste AI1 para 5 V e confirme com Enter ou retirada de foco.
2. Ative DI2 (horário), depois DI1 (gira). Aguarde estabilizar em 34,5 Hz.
3. Consulte P0012 e P0013 em Parâmetros. A palavra bruta P0012 deve ser 3 (bits 0 e 1); P0013 deve ser 3 (DO1 e DO2 ON).
4. Desative DI2 mantendo DI1 ativo. Aguarde reversão até −34,5 Hz no gráfico. P0012 = 1; P0005 indica magnitude positiva. AO1 permanece positivo.
5. Desative DI1 e aguarde parar. P0012 = 0, DO1 ON e DO2 OFF (P0013 = 1).

**Aceitação:** gira/para e direção respondem às entradas; não há necessidade de comando IHM nem comunicação.

## E02 — Referência analógica 0–10 V e realimentação

Ative DI2 e DI1. Ajuste AI1 sucessivamente para 0, 2,5, 5, 7,5 e 10 V. Aguarde estabilizar em cada ponto (até 10 s para uma rampa completa). Compare P0018, P0005, AO1 e P0014.

O modelo aplica a faixa P0133–P0134 à entrada processada: f = 3 + 63 × AI1/10. Para AO1 de frequência: V = 10 × |f|/66.

| AI1 | P0018 | Frequência esperada | AO1 esperado |
| ---: | ---: | ---: | ---: |
| 0 V | 0% | 3 Hz | 0,45 V |
| 2,5 V | 25% | 18,75 Hz | 2,84 V |
| 5 V | 50% | 34,5 Hz | 5,23 V |
| 7,5 V | 75% | 50,25 Hz | 7,61 V |
| 10 V | 100% | 66 Hz | 10 V |

P0005 é quantizado em 0,1 Hz; diferenças de arredondamento na última casa são esperadas. Compare AO1 com tolerância de 0,02 V e frequência com tolerância de 0,1 Hz, após estabilizar. P0014 mostra percentual da saída analógica, não a tensão.

**Importante:** 0 V resulta na frequência mínima enquanto DI1 permanece ativo. Para parar, desative DI1. Este é o mapeamento do modelo com zona morta inativa, não uma garantia de comportamento em qualquer parametrização física.

## E03 — Sinais de corrente 4–20 mA

1. Pare o motor desativando DI1. Em Parâmetros, altere P0233 para 1 (4–20 mA) e P0253 para 2 (4–20 mA).
2. Na Bancada, selecione mA no campo AI1, ajuste 4 mA e confirme.
3. Com DI2 ativo, acione DI1. Teste 4, 12 e 20 mA, aguardando estabilização.

| AI1 | P0018 | Frequência | AO1 |
| ---: | ---: | ---: | ---: |
| 4 mA | 0% | 3 Hz | 4,73 mA |
| 12 mA | 50% | 34,5 Hz | 12,36 mA |
| 20 mA | 100% | 66 Hz | 20 mA |

AO1 = 4 + 16 × |f|/66 mA. Ao parar, AO1 retorna a 4 mA, não a zero. Desative DI1 e aguarde parar; reaplique o perfil Pronto para DIO/AIO para restaurar a configuração.

## E04 — Reparametrização de terminais

1. Com motor parado, altere P0276 para 11 (em operação). Na bancada, confirme que o rótulo continua DO2 e que o tooltip informa a nova função.
2. Ative DI2, ajuste AI1 para 0 V e acione DI1. Aguarde 3 Hz. DO2 deve ficar ON, mesmo abaixo do limiar original de subida Fx + histerese = 3,5 Hz.
3. Desative DI1 e aguarde parar; DO2 deve ficar OFF.
4. Altere P0276 para 2 novamente. Mantenha AI1 em 0 V e ligue DI1: DO2 permanece OFF a 3 Hz, partindo de zero.
5. Ajuste AI1 a 5 V e aguarde: DO2 fica ON. Retorne AI1 a 0 V: DO2 permanece ON a 3 Hz, acima do limiar de descida de 2,5 Hz. Desative DI1: DO2 desliga durante a desaceleração.

**Aceitação:** funções das saídas mudam conforme os parâmetros e a histerese evita alternância próxima do limiar. Os terminais não têm funções fixas impostas pela GUI.

## E05 — JOG e reset por DI

1. Com DI1 OFF e DI2 ON, ative DI4; aguarde frequência de 5 Hz (P0122).
2. Desative DI4; aguarde frequência zero.
3. Ajuste AI1 para 5 V, ative DI1 e aguarde estabilizar.
4. Injete F0070. Frequência e corrente devem zerar; DO1 OFF, P0049 = 70.
5. Desative DI1. Acione DI3 com a causa ainda ativa: falha permanece. Desative DI3.
6. Clique em Remover causa e acione DI3 novamente: P0049 = 0, P0050 = 70, DO1 ON. Desative DI3.
7. Confirme que não há giro até acionar DI1; finalize desativando DI1 e aguardando parada.

**Aceitação:** JOG obedece ao terminal configurado, reset requer borda e remoção da causa. O procedimento mantém DI1 desligado durante o reset para evitar solicitação de partida.

## Encerramento

Com motor parado, restaure Padrão de fábrica. Registre resultados na [ficha](registro.md) ou comunique a aprovação qualitativa, descrevendo qualquer divergência. Abra issues com prefixo LAB02-E01 a LAB02-E05. Não modifique a release.

## Referências

- [Interface gráfica](../../docs/desktop-ui.md)
- [Especificação de parâmetros](../../docs/parameter-specification.md)
- [Modelo comportamental](../../docs/behavioral-model.md), seção 5
- Implementação de referência da beta.1: VirtualIO, DriveModel e Preset.IO_READY.

Valores previstos pelo modelo da release, sem validação de equivalência elétrica com equipamento físico.

[Voltar aos laboratórios](../README.md)
