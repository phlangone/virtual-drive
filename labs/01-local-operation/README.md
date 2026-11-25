# Laboratório 01 — Operação local do inversor

**Versão de referência:** v0.1.0-beta.1 · **Estado:** execução confirmada pelo usuário; sem medições registradas  
**Duração estimada:** 15–25 minutos.

## Objetivo

Operar o inversor pela IHM virtual e verificar referências, rampas, sentido de giro, grandezas simuladas, permissões de parâmetros e comportamento de uma falha. Este ensaio estabelece uma referência para os laboratórios de I/O e comunicação.

## Pré-requisitos

- Computador Windows x64.
- [VirtualDrive v0.1.0-beta.1](https://github.com/phlangone/virtual-drive/releases/tag/v0.1.0-beta.1), ZIP completo extraído.
- Nenhum ESP32, adaptador serial, Python ou servidor Modbus necessário.

## Bancada

```mermaid
flowchart LR
    HMI["IHM virtual"] --> D["Modelo do inversor"]
    D --> M["Modelo do motor"]
    M --> T["Monitoramento e gráfico"]
    L["Carga mecânica virtual"] --> M
    F["Injeção de falhas"] --> D
```

## 1. Preparação

1. Execute VirtualDrive.exe. Confirme a versão beta.1 (a barra de status usa a grafia Python 0.1.0b1).
2. Em Preferências, selecione português brasileiro e aplique Padrão de fábrica. Caso necessário, pare o motor e o servidor antes.
3. Retorne à Bancada. Confirme modo LOC, motor parado, sentido horário, ausência de falha e servidor não iniciado.
4. Confirme carga mecânica de 50% e tensão de alimentação de 220 V.
5. Em Parâmetros, consulte os valores abaixo; restaure o perfil se houver divergência.

| Parâmetro | Função | Valor inicial |
| --- | --- | --- |
| P0100 | Aceleração | 10 s |
| P0101 | Desaceleração | 10 s |
| P0105 | Seleção de rampa | 2 (DI; com entradas inativas, primeira rampa) |
| P0121 | Referência IHM | 3 Hz |
| P0122 | Referência JOG | 5 Hz |
| P0133 | Velocidade mínima | 3 Hz |
| P0134 | Velocidade máxima | 66 Hz |
| P0220 | Seleção LOC/REM | 2 |
| P0221 | Referência local | 0 (IHM) |
| P0223 | Sentido local | 2 (IHM) |
| P0224 | Gira/para local | 0 (IHM) |
| P0225 | JOG local | 1 (IHM) |
| P0400 | Tensão nominal do motor | 220 V |
| P0401 | Corrente nominal do motor | 3,5 A |
| P0402 | Rotação nominal do motor | 1720 rpm |
| P0403 | Frequência nominal | 60 Hz |

Na bancada, selecione a janela de 10 s ou 30 s no gráfico e habilite referência, frequência e corrente. Para confirmar alterações em campos numéricos, pressione Enter ou retire o foco do campo.

## 2. Ensaios

### E01 — Gira/para e rampas

1. Ajuste a referência da IHM para 30 Hz, confirme e clique em GIRA.
2. Observe a subida da frequência até 30 Hz; anote o tempo aproximado.
3. Clique em PARA e observe a desaceleração até zero.
4. Em Parâmetros, ajuste P0100 e P0101 para 5 s (valor de engenharia, não palavra bruta).
5. Repita o teste, com janela de 5 s ou 10 s.

A rampa do modelo usa P0134 como base. Assim, com referência de 30 Hz e limite de 66 Hz:

- Rampa de 10 s: 30/66 × 10 ≈ 4,55 s.
- Rampa de 5 s: 30/66 × 5 ≈ 2,27 s.

**Esperado:** rampas aproximadamente lineares, sem ultrapassar a referência; corrente zero e P0005 = 0 após parar. A referência pode permanecer em 30 Hz quando parado. A janela de 5 s deve mostrar a rampa curta com margem vertical. Use tolerância de ±0,5 s como critério didático para leitura manual do gráfico, não como especificação WEG.

### E02 — Telemetria e carga mecânica

Mantenha referência de 30 Hz, sentido horário e motor girando estabilizado. Altere a carga na seção Simulação para 0%, 50% e 100%, confirmando cada valor e aguardando estabilização.

| Carga | Frequência | Rotação estimada | Corrente estimada | Tensão de saída |
| ---: | ---: | ---: | ---: | ---: |
| 0% | 30 Hz | 900 rpm | 1,40 A | 110 V |
| 50% | 30 Hz | 880 rpm | 2,13 A | 110 V |
| 100% | 30 Hz | 860 rpm | 3,50 A | 110 V |

Os valores são previsões do modelo representativo, não medições de um motor real. A frequência permanece constante, a corrente aumenta e a rotação diminui com o escorregamento. A tensão de saída é estimada pelo modelo escalar V/f. P0003 e P0007 apresentam valores quantizados; considere a resolução de 0,1 A e 1 V ao comparar com o monitor. Retorne carga a 50%.

### E03 — Sentido de giro e JOG

1. Com 30 Hz e motor em operação, clique em Horário para selecionar Anti-horário.
2. Observe a frequência cruzar zero antes de atingir −30 Hz. Com rampas de 5 s, a reversão completa deve durar aproximadamente 4,55 s.
3. Confira que P0005 permanece positivo (magnitude) mesmo quando o gráfico indica frequência negativa.
4. Clique em PARA e aguarde zero. Retorne ao sentido horário.
5. Pressione e mantenha JOG por aproximadamente 2 s; solte.

**Esperado:** frequência e rotação com sinal negativo na reversão; JOG estabiliza próximo a 5 Hz, depois para por rampa ao soltar. P0681 é uma palavra normalizada com sinal, não uma medida direta em rpm.

### E04 — Edição e permissões

1. Com motor parado, ajuste P0134 para 40 Hz, mantendo P0133 em 3 Hz.
2. Defina referência de 50 Hz e acione GIRA. Aguarde estabilização.
3. Em Parâmetros, tente editar P0400 enquanto o motor gira.
4. Tente editar P0005.

**Esperado:** referência efetiva e frequência limitadas a 40 Hz (o campo de referência solicitado pode continuar em 50 Hz); configuração P0400 não editável em operação; P0005 somente leitura. Pare o motor, retorne P0134 a 66 Hz e referência a 30 Hz.

### E05 — Falha e reset

1. Acione GIRA e aguarde 30 Hz.
2. Na seção Simulação, selecione F0070 (sobrecorrente) e clique em Injetar.
3. Verifique frequência e corrente zero, P0049 = 70 e P0050 = 70.
4. Clique em RESET na IHM sem remover a causa.
5. Clique em Remover causa e novamente em RESET. Verifique P0049 = 0 e P0050 = 70.
6. Confirme que não houve partida automática. Clique em PARA e depois em GIRA para retomar a operação; finalize clicando em PARA.

**Esperado:** falha permanece ativa enquanto a causa existe; após remover a causa, reset limpa falha atual, mas mantém última falha. A retomada exige novo comando de partida. A parada imediata é uma simplificação do modelo, não uma função de segurança.

## 3. Encerramento

Com motor e servidor parados, aplique Padrão de fábrica para restaurar o estado inicial. Não prossiga ao laboratório seguinte com parâmetros modificados inadvertidamente.

## 4. Registro de resultados

Preencha o [registro de execução](registro.md) com os valores realmente observados. Capture o gráfico de rampa, as grandezas em 30 Hz e o estado de falha antes do reset. Marque aprovado, divergente ou não executado para cada ensaio.

Se houver divergência, abra uma issue com título como `[LAB01-E03] Descrição do problema`. Não altere a beta.1 para contornar silenciosamente um defeito.

## Referências

- [Especificação de parâmetros](../../docs/parameter-specification.md): movimento, fontes de comando e telemetria.
- [Modelo comportamental](../../docs/behavioral-model.md): rampas, motor V/f e falhas.
- [Interface gráfica](../../docs/desktop-ui.md).
- Manual de programação WEG CFW500 V3.9X, documento 10006739493/09: capítulos 14 (rampas), 15 (I/O) e 18 (falhas), conforme referências técnicas do projeto.

Os resultados numéricos foram calculados a partir do modelo implementado na beta.1. Não constituem especificações de desempenho de um equipamento real.

[Voltar aos laboratórios](../README.md)
