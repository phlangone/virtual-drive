# Modelo comportamental

**Revisão:** 0.2 · **Estado:** Implementação sem GUI; validação pendente

Este documento descreve o modelo simplificado e determinístico usado em testes de integração em rede. Não é uma reprodução verificada do firmware do CFW500 nem uma simulação elétrica de alta fidelidade.

## 1. Estado e tempo

Uma instância do inversor mantém fontes independentes de comando da IHM, entradas digitais, serial e Ethernet.

- Resolver fontes de comando e referência por P0220–P0228 e P0105.
- Impedir atuação do transporte inativo.
- Usar relógio monotônico e operação determinística `tick(dt)`, com intervalo proposto de 20 ms.
- Injetar relógio nos testes unitários; não gerar telemetria aleatória.

### Prioridade de estados

| Condição | Resposta do modelo |
| --- | --- |
| Falha, subtensão ou configuração | Inibir operação |
| Desabilitação geral | Remover saída elétrica |
| Gira ou JOG | Habilitar rampa selecionada |
| Parada por rampa | Permanecer em RUN até terminar a desaceleração |

Distinguir comando gira, habilitação, frequência de saída e rotação do eixo. Reset não deve limpar causa ativa. Verificar borda de reset e religamento no manual de programação; política provisória evita partidas inesperadas.

## 2. Motor representativo

| Grandeza | Símbolo | Valor de referência |
| --- | --- | ---: |
| Tipo de motor | — | Indução trifásica |
| Número de polos | $p$ | 4 |
| Potência nominal do eixo | $P_n$ | 750 W |
| Tensão nominal de linha | $V_n$ | 220 V |
| Frequência nominal | $f_n$ | 60 Hz |
| Rotação nominal do eixo | $n_n$ | 1720 rpm |
| Corrente nominal | $I_n$ | 3.5 A |
| Fator de potência nominal | $\mathrm{PF}_n$ | 0.80 |
| Rendimento nominal | $\eta$ | 0.80 |

> [!NOTE]
> Dados ilustrativos arredondados, não dados de placa do fabricante. Corrente, fator de potência e rendimento nominais não fecham exatamente o balanço de potência. Usar modelo consistente em vez de forçar todos os valores nominais independentemente.

A carga mecânica ajustável é representada por $L\in[0,1]$. O modelo assume apenas controle escalar V/f; chaveamento, saturação, modelos térmicos e de segurança detalhados estão excluídos.

## 3. Dinâmica

### 3.1. Referência de rede

Seja $r$ a palavra de referência de rede com sinal e $d$ o multiplicador de sentido, com $d=+1$ quando bit 2 de controle está ativo e $d=-1$ caso contrário.

$$
f_{\mathrm{ref}}=d\,\frac{r}{8192}\,f_n
$$

Aqui, $f_n$ corresponde a P0403. Resolver JOG e fonte de referência selecionada, limitando a magnitude em operação por P0133 e P0134. O alvo é zero no comando para.

### 3.2. Aceleração e desaceleração

As inclinações das rampas lineares (manual de programação, capítulo 14) são:

$$
a_{\mathrm{acc}}=\frac{f_{\max}}{t_{\mathrm{acc}}}
$$

$$
a_{\mathrm{dec}}=\frac{f_{\max}}{t_{\mathrm{dec}}}
$$

onde $f_{\max}$ é P0134, e os tempos de rampa vêm de P0100/P0101 ou P0102/P0103.

A cada tick, aproximar frequência de saída do alvo sem ultrapassagem. Na reversão, desacelerar até zero antes de acelerar no sentido oposto.

Desabilitação geral ou falha remove saída energizada imediatamente. Uma aproximação opcional de roda livre pode usar constante de tempo fixa, separada da frequência de saída.

> [!IMPORTANT]
> A base P0134 é confirmada pelo capítulo 14. Referência de rede zero é tratada como zero no modelo; verificar em hardware. Parada rápida tem restrições em V/f conforme manual RTU; não se alega comportamento integral do inversor real.

## 4. Equações de telemetria

Todas as equações abaixo são aproximações propostas. Seja $f$ a magnitude da frequência de saída energizada.

### 4.1. Rotação do motor

Rotação síncrona:

$$
n_s=\frac{120f}{p}
$$

Escorregamento nominal:

$$
s_n=\frac{\frac{120f_n}{p}-n_n}{\frac{120f_n}{p}}
$$

Magnitude estimada da rotação do eixo:

$$
n=n_s\left[1-\operatorname{clamp}(Ls_n,0,0.2)\right]
$$

Aplicar sentido de giro para obter rotação com sinal. Rotações em rpm.

### 4.2. Tensão de saída e link DC

Tensão de linha de saída aproximada:

$$
V=V_n\min\left(\frac{f}{f_n},1\right)
$$

Tensão aproximada do link DC, independente do estado de operação:

$$
V_{\mathrm{DC}}\approx\sqrt{2}\,V_{\mathrm{supply}}
$$

### 4.3. Torque do motor

Torque nominal:

$$
T_n=\frac{P_n}{2\pi n_n/60}
$$

Torque de carga em operação aproximado por:

$$
T=
\begin{cases}
LT_n, & f\leq f_n\\
LT_n\frac{f_n}{f}, & f>f_n
\end{cases}
$$

O segundo caso representa região simplificada de potência constante acima da frequência nominal.

### 4.4. Corrente do motor

Usar componente de corrente de magnetização:

$$
I_0=0.4I_n
$$

A corrente estimada é:

$$
I=
\begin{cases}
\sqrt{I_0^2+L^2(I_n^2-I_0^2)}, & \text{saída energizada}\\
0, & \text{saída desabilitada}
\end{cases}
$$

### 4.5. Potência e fator de potência

Potência mecânica estimada:

$$
P_m=\left|T\frac{2\pi n}{60}\right|
$$

Potência elétrica ativa aproximada:

$$
P_e=\min\left(\frac{P_m}{\eta}+P_{\mathrm{loss}},\sqrt{3}VI\right)
$$

Termo provisório de perdas a vazio varia com frequência e diminui com carga. Implementação usa 5% da potência nominal do eixo na frequência nominal e sem carga. Calibração permanece em aberto.

Fator de potência:

$$
\mathrm{PF}=
\begin{cases}
\frac{P_e}{\sqrt{3}VI}, & VI>0\\
0, & VI=0
\end{cases}
$$

P0010 mapeia provisoriamente potência elétrica de saída; confirmar semântica exata.

### 4.6. Energia e tempo de operação

Para passo $\Delta t$ em segundos e potência em watts:

$$
E_{k+1}=E_k+\frac{P_e\Delta t}{3.6\times10^6}
$$

$$
h_{k+1}=h_k+\frac{\Delta t}{3600}
$$

Energia (P0044) em kWh. Tempo de operação (P0043) acumula apenas enquanto habilitado. Manter acumuladores em ponto flutuante e quantizar somente na fronteira dos registradores.

### 4.7. Realimentação de rede

P0681 representa realimentação normalizada com sinal equivalente à frequência. Confirmar relação com rotação em V/f. P0005 informa magnitude da frequência de saída.

## 5. Terminais funcionais

### 5.1. Entradas digitais

- DI1–DI4 são acionadas pela GUI.
- P0012 informa estados lógicos reais.
- Rotear entradas por P0263–P0266 e fonte de comando selecionada.
- Implementar reset por transição e intertravamento de habilitação geral.
- Verificar prioridade e polaridade exatas das DI no capítulo 15.

### 5.2. Entrada analógica

AI1 aceita tensão ou corrente conforme tipo de sinal. Normalizar em percentual e aplicar ganho, offset e filtragem conforme manual. P0018 informa valor processado.

Usar AI1 como referência somente quando configurada. Suportar configuração remota de fábrica AI/DI, não apenas perfis de rede.

### 5.3. Saídas digitais

Recalcular DO1 e DO2 a cada tick conforme P0275/P0276.

| Configuração | Comportamento |
| --- | --- |
| DO1 de fábrica | Sem falha |
| DO2 de fábrica | Frequência acima do limiar, com histerese P0287/P0288 |
| Opção de rede 20 | Seguir bits correspondentes de P0695 |

### 5.4. Saída analógica

AO1 segue variável selecionada por P0251 ou registradores P0696/P0697/P0698, com ganho e faixa de tensão/corrente configurada.

Para saída controlada por rede, 32767 representa 100%. P0014 informa percentual.

Implementação segue tabela 15.3 para normalização de velocidade e torque. Escalas AO de corrente/potência usam corrente/tensão do motor como aproximação de P0295/P0296. Histerese DO usa P0288 ± P0287. AI1 usa mapeamento de fábrica sem zona morta entre P0133 e P0134. Bits I/O não utilizados permanecem zero.

## 6. Watchdog de comunicação

Apenas um transporte ativo. Armar watchdog após primeiro telegrama válido, usar tempo monotônico e desabilitar quando timeout configurado é zero.

| Transporte | Parâmetro de timeout | Alarme | Falha | Estado |
| --- | --- | --- | --- | --- |
| RTU | P0314 | A0128 | F0228 | P0316 |
| TCP | P0806 | A0149 | F0249 | P0801 |

### 6.1. Ação de erro (P0313)

| Valor | Ação |
| ---: | --- |
| 0 | Sem ação |
| 1 | Parada por rampa |
| 2 | Desabilitação geral / roda livre |
| 3 | Mudar para local |
| 4 | Mudar para local retendo comando e referência nas condições documentadas |
| 5 | Reter falha independentemente da fonte de comando |

Para opção 4, implementar caminho IHM suportado; retenção só nas condições documentadas IHM/três fios e IHM/potenciômetro eletrônico. Combinações não suportadas não garantem retenção.

Limpar alarmes ao recuperar tráfego válido. Falhas retidas exigem reset após remover causa. Não ocorre timeout durante ociosidade inicial.

### 6.2. Interrupção de comunicação

Interrupção pela GUI descarta respostas reais e não atualiza watchdog. Cenário separado de desconexão TCP pode fechar conexões. Reabilitar comunicação permite requisições novamente.

Alarme/falha de acesso TCP A0148/F0248 pode ser injetado. P0849 reinicializa interface Ethernet virtual e retorna a zero.

## 7. Injeção de falhas

| Código | Condição injetada |
| --- | --- |
| F0021 | Subtensão |
| F0022 | Sobretensão |
| F0051 | Sobretemperatura IGBT |
| F0070 | Sobrecorrente |
| F0072 | Sobrecarga do motor |

Falhas de comunicação da seção 6 também são suportadas. Painel sincroniza códigos de alarme/falha e palavra de estado. Manter falha atual e última; remover causa injetada é separado do reset.

Verificar prioridade, múltiplas falhas e rótulos no capítulo 18. Política inicial permite uma falha e um alarme injetados ativos. Tensão de alimentação e carga representam entradas ambientais; curvas automáticas de proteção física fora do escopo.

## 8. Verificação

- Partida, parada, reversão e limites com relógio simulado.
- Roteamento local/remoto e máscaras de controle/estado suportadas.
- Escala com sinal, tendências a vazio e nominais.
- Saída zero quando desabilitada e energia acumulada monotonicamente.
- Ações DI e roteamento AO/DO.
- Ociosidade inicial, recuperação do watchdog e ações P0313.
- Reset e prevenção de religamento inesperado.

Comparar capturas representativas com CFW500 físico quando disponível.

## 9. Limites da implementação

- Relógio sem GUI avançado pelo chamador; usar ticks de 20 ms em cenários temporizados.
- Saída elétrica e rotação caem imediatamente a zero na desabilitação geral ou falha; roda livre não modelada.
- Parada rápida usa desaceleração normal na aproximação escalar, não função de segurança.
- Tensão de alimentação atualiza link DC; proteções elétricas são injetadas, não inferidas automaticamente.
- Ações do watchdog modeladas; supressão real de telegramas e reconexão TCP dependem dos adaptadores. Escala P0806 provisória.
- Uma causa de alarme e uma de falha injetadas podem coexistir; primeira falha retida até reset, alarmes injetados têm precedência sobre alarmes de comunicação.
- Validação física pendente. Consulte o [guia de desenvolvimento](development.md) para executar testes.

---

[Visão geral](../README.md) · [Especificação de parâmetros](parameter-specification.md) · [Arquitetura](architecture.md)
