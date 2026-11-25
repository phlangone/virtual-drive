# Especificação de parâmetros

**Revisão:** 0.1 · **Estado:** Base de projeto

Base de projeto, não réplica verificada do firmware. Referências: manual de programação V3.9X 10006739493/09 (referência rápida e capítulos 7, 14, 15, 18–20); RTU 10001316347/03 capítulos 3, 5–7; Ethernet 10003256298/03 capítulos 5, 6, 10. Manual de programação rege padrões do núcleo; manual Ethernet rege particularidades Ethernet. Resolver conflitos explicitamente antes de implementar.

## Contrato de registradores

Todos os parâmetros suportados são holding registers de 16 bits. O endereço do registrador com base zero equivale ao número do parâmetro.

### Funções suportadas

| Código de função | Operação |
| --- | --- |
| 03 | Ler holding registers |
| 06 | Escrever um registrador |
| 16 | Escrever múltiplos registradores |
| 43 / MEI 14 | Ler identificação do dispositivo |

FC01, FC02, FC04, FC05 and FC15 estão excluídos (SoftPLC).

### Exceções

| Código | Condição |
| --- | --- |
| 01 | Função não suportada |
| 02 | Endereço não mapeado |
| 03 | Valor inválido ou escrita proibida |

Valores de enumeração não suportados não devem ser aceitos silenciosamente. Validar todos os valores de uma escrita múltipla antes de aplicar; política determinística proposta cuja semântica no equipamento real precisa ser verificada.

### Codificação e acesso

Decodificar valores com sinal em complemento de dois. Para grandezas numéricas escalonadas:

$$
x_{\mathrm{engineering}}=\frac{x_{\mathrm{raw}}}{S}
$$

onde $S$ é o fator de escala. Enumerações, campos de bits e palavras normalizadas de rede são exceções.

| Acesso | Significado |
| --- | --- |
| R | Somente leitura |
| W | Leitura/escrita |
| C | Configurável com motor parado |
| N | Escrita apenas pela rede apropriada |

Padrões em unidades de engenharia, salvo indicação. Traço indica valor calculado.

## Telemetria

| Parâmetro | Significado | Acesso | Escala |
| --- | --- | --- | --- |
| `P0001` | Referência de velocidade (escala fixa de fábrica) | R | 10 |
| `P0002` | Velocidade de saída (escala fixa de fábrica) | R | 10 |
| `P0003` | Corrente do motor A | R | 10 |
| `P0004` | Link DC V | R | 1 |
| `P0005` | Frequência de saída Hz | R | 10 |
| `P0006` | Estado do inversor | R | enumeração |
| `P0007` | Tensão de saída V | R | 1 |
| `P0009` | Torque do motor % | R | 10 com sinal |
| `P0010` | Potência de saída kW | R | 10 |
| `P0011` | Fator de potência | R | 100 com sinal |
| `P0012` | Estado DI | R | bits |
| `P0013` | Estado DO | R | bits |
| `P0014` | AO1 % | R | 10 |
| `P0018` | AI1 % | R | 10 com sinal |
| `P0043` | Tempo habilitado h | R | 10 |
| `P0044` | Energia de saída kWh | R | 1 |
| `P0048` | Alarme atual | R | código |
| `P0049` | Falha atual | R | código |
| `P0050` | Última falha | R | código |

Estados P0006 implementados: 0 pronto, 1 operação, 2 subtensão, 3 falha, 5 configuração. Demais fora do escopo. P0001/P0002 usam escala fixa de fábrica: bruto 600 na frequência nominal (P0403); P0208–P0210 não implementados. Verificar semântica exata da potência em hardware.

## Movimento e motor

| Parâmetro | Significado | Acesso | Padrão | Escala / faixa |
| --- | --- | --- | --- | --- |
| `P0100` | Aceleração | W | 10 s | 10; 0.1–999 s |
| `P0101` | Desaceleração | W | 10 s | igual |
| `P0102` | Segunda aceleração | W | 10 s | igual |
| `P0103` | Segunda desaceleração | W | 10 s | igual |
| `P0105` | Seleção de rampa | W | 2 | 0 primeira, 1 segunda, 2 DI, 3 serial, 5 rede |
| `P0121` | Referência IHM | W | 3 Hz | 10; 0–500 Hz |
| `P0122` | Referência JOG | W | 5 Hz | 10 com sinal; −500–500 Hz |
| `P0133` | Velocidade mínima | W | 3 Hz | 10; 0–500 Hz |
| `P0134` | Velocidade máxima | W | 66 Hz | 10; 0–500 Hz |
| `P0399` | Rendimento do motor | C | 80% proposto | 10; 50.0–99.9% |
| `P0400` | Tensão nominal | C | 220 V proposto | 1; 200–600 V |
| `P0401` | Corrente nominal | C | 3.5 A proposto | 10; 0–400 A |
| `P0402` | Rotação nominal | C | 1720 rpm proposto | 1; 0–30000 rpm |
| `P0403` | Frequência nominal | C | 60 Hz proposto | 1; 0–500 Hz |
| `P0404` | Potência nominal | C | 5 (0.75 kW) | enumeração WEG 0–27 |
| `P0407` | Fator de potência nominal | C | 0.80 proposto | 100; 0.50–0.99 |

Valores representativos, não padrões universais de fábrica; quatro polos fixos no modelo inicial. Codificação segue manual de programação, pp. 0-14–0-15. Validade física entre parâmetros permanece requisito.

## Fontes de comando (C)

| Parâmetro | Fábrica | Códigos de opção suportados |
| --- | --- | --- |
| `P0220` LOC/REM | 2 | 0 LOC fixo; 1 REM fixo; 2/3 IHM inicial LOC/REM; 4 DI; 5/6 serial inicial LOC/REM; 9/10 Ethernet inicial LOC/REM |
| `P0221` referência local | 0 | 0 IHM, 1 AI1, 9 serial, 11 Ethernet |
| `P0222` referência remota | 1 | igual |
| `P0223` sentido local | 2 | 0 horário, 1 anti-horário, 2/3 IHM, 4 DI, 5/6 serial, 9/10 Ethernet |
| `P0224` gira/para local | 0 | 0 IHM, 1 DI, 2 serial, 4 Ethernet |
| `P0225` JOG local | 1 | 0 inativo, 1 IHM, 2 DI, 3 serial, 5 Ethernet |
| `P0226` sentido remoto | 4 | igual a `P0223` |
| `P0227` gira/para remoto | 1 | igual a `P0224` |
| `P0228` JOG remoto | 2 | igual a `P0225` |

### Perfis prontos para rede

| Parâmetro | RTU Ready | TCP Ready |
| --- | ---: | ---: |
| `P0220` | 1 | 1 |
| `P0222` | 9 | 11 |
| `P0226` | 5 | 9 |
| `P0227` | 2 | 4 |
| `P0228` | 3 | 5 |
| `P0105` | 3 | 5 |

Configurações locais mantêm valores de fábrica. São perfis do simulador, não resets de fábrica.

O perfil DIO/AIO (`io-ready`) usa P0220=1, P0222=1, P0226=4, P0227=1, P0228=2 e P0105=0, com terminais configurados conforme o [guia da interface](desktop-ui.md).

## I/O virtual

| Parâmetro | Significado | Acesso | Padrão | Opções suportadas |
| --- | --- | --- | --- | --- |
| `P0231` | Função AI1 | C | 0 | 0 referência, 1 sem função |
| `P0232` | Ganho AI1 | W | 1.000 | 0–9.999, escala 1000 |
| `P0233` | Sinal AI1 | C | 0 | 0 normal 0–10V/20mA, 1 4–20mA, 2 invertido com base zero, 3 20–4mA |
| `P0234` | Offset AI1 % | W | 0 | ±100, escala 10 com sinal |
| `P0235` | Filtro AI1 | W | 0 s | 0–16, escala 100 |
| `P0251` | Função AO1 | W | 2 | 0 referência, 1 sem função, 2 velocidade real, 5 corrente, 8 potência, 11 torque, 18/19/20 valores de rede |
| `P0252` | Ganho AO1 | W | 1.000 | 0–9.999, escala 1000 |
| `P0253` | Sinal AO1 | W | 0 | 0 0–10V, 1 0–20mA, 2 4–20mA, 3 10–0V, 4 20–0mA, 5 20–4mA |
| `P0263–266` | Função DI1–4 | C | 1/8/20/10 | 0 sem função, 1 gira/para, 2 habilita, 8 sentido, 9 LOC/REM, 10 JOG, 14 segunda rampa, 20 reset |
| `P0275–276` | Função DO1–2 | W | 13/2 | 0 sem função, 2 frequência acima de Fx, 4 na referência, 10 remoto, 11 em operação, 12 pronto, 13 sem falha, 20 `P0695`, 21 horário, 26 falha, 35 sem alarme, 36 sem falha/alarme, 52 anti-horário |
| `P0287` | Histerese Fx | W | 0.5 Hz | 0–10, escala 10 |
| `P0288` | Limiar Fx | W | 3 Hz | 0–500, escala 10 |
| `P0695` | Palavra DO de rede | N | 0 | 0–31, bits 0–1 conectados |
| `P0696–698` | Valores AO de rede | N | 0 | com sinal 16 bits, 32767 = 100% |

Função AO1 é P0251 (P0254 é AO2); exemplo do manual Ethernet contém numeração AO inconsistente. Usar manual de programação. Confirmar ordem de ganho/offset, normalização de referência e histerese DO exata. DI na GUI representa entradas lógicas, não ligação NPN/PNP.

## Rede e diagnóstico

| Parâmetro | Significado | Acesso | Padrão / valores |
| --- | --- | --- | --- |
| `P0308` | Endereço RTU | C | 1; 1–247 |
| `P0310` | Baud | C | 1; 0=9600,1=19200,2=38400 |
| `P0311` | Formato serial | C | 1; 0=8N1,1=8E1,2=8O1,3=8N2,4=8E2,5=8O2 |
| `P0312` | Protocolo serial | C | 2=RTU serial 1; única opção RTU suportada |
| `P0313` | Ação de erro de comunicação | C | 1; 0–5 |
| `P0314` | Watchdog serial | C | 0.0 s; 0–999 s, escala 10 |
| `P0316` | Estado serial | R | 0 inativo,1 ativo,2 erro de watchdog |
| `P0680` | Palavra de estado | R | calculado |
| `P0681` | Velocidade real normalizada | R | com sinal 16 bits |
| `P0682` | Controle serial | N RTU | 0 |
| `P0683` | Referência serial | N RTU | 0 |
| `P0684` | Controle Ethernet | N TCP | inicial 0 (premissa do simulador) |
| `P0685` | Referência Ethernet | N TCP | inicial 0 (premissa do simulador) |
| `P0800` | ID Ethernet | R | 1 perfil TCP ativo, caso contrário 0 |
| `P0801` | Estado Ethernet | R | 0 configuração,1 inicialização,2 espera,3 ocioso,4 ativo,5 erro,7 exceção,8 erro de acesso |
| `P0803` | Taxa Ethernet | C | 0 auto; apenas metadados |
| `P0806` | Timeout TCP | C | 0 desabilitado; provisório 0–65.5 s, escala 10 |
| `P0810` | Modo IP | C | 1 DHCP; 0 estático; metadados |
| `P0811–814` | Octetos IP | C | 192/168/0/14; metadados |
| `P0815` | CIDR | C | 24; 1–31; metadados |
| `P0816–819` | Octetos gateway | C | 0/0/0/0; metadados |
| `P0849` | Aplicar configuração Ethernet | C | 0 normal,1 aplicar/reiniciar Ethernet simulada; retorno automático a 0 |

Endereço/porta reais são configurações da aplicação, não registradores WEG. Sem alterar rede do computador. Palavras do transporte inativo são legíveis para diagnóstico, mas não graváveis pela interface errada. Configurações seriais valem após resposta ou reinício explícito; confirmar momento no equipamento real. Manual RTU p.11 diverge de p.13–14 em P0312; usar opção 2 conforme tabela detalhada. 

### Palavra de controle (P0682 / P0684)

| Bit | Função |
| ---: | --- |
| 0 | Gira |
| 1 | Habilitação geral |
| 2 | Sentido |
| 3 | JOG |
| 4 | Remoto |
| 5 | Segunda rampa |
| 6 | Parada rápida |
| 7 | Reset de falhas |
| 8–15 | Reservado |

### Palavra de estado (P0680)

| Bit | Função |
| ---: | --- |
| 0 | STO |
| 1 | Comando gira |
| 2 | Fire Mode (manual Ethernet mais recente) |
| 3 | Reservado |
| 4 | Parada rápida |
| 5 | Segunda rampa |
| 6 | Configuração |
| 7 | Alarme |
| 8 | Operação / rampa ativa |
| 9 | Habilitação geral |
| 10 | Horário |
| 11 | JOG |
| 12 | Remoto |
| 13 | Subtensão |
| 14 | PID automático |
| 15 | Falha |

Bits de funcionalidades não suportadas permanecem zero.

### Palavras de velocidade normalizada

Para referência e realimentação, valor bruto com sinal $r=8192$ corresponde à frequência nominal $f_n$ (P0403).

$$
f=\frac{r}{8192}f_n,\qquad -32768\leq r\leq32767
$$

Sentido da referência é o sinal da referência multiplicado por $+1$ quando bit 2 de controle está ativo, ou $-1$ caso contrário.

## Verificações restantes

- [x] P0314 padrão, faixa e escala (manual RTU p. 15).
- [ ] Confirmar unidade/faixa P0806 em hardware; resolução provisória 0,1 s e faixa 0–65,5 do manual de programação.
- [x] P0001/P0002 escala fixa de fábrica (manual de programação 5-5 e 19-1).
- [x] Codificação dos parâmetros do motor (manual de programação pp. 0-14–0-15).
- [ ] Base de rampa e normalização AO.
- [ ] Comportamento da borda de reset e dependências do perfil de fábrica.
- [ ] Campos de identificação e comportamento exato das exceções RTU/TCP.

Verificar com manuais e testes físicos quando disponíveis. Não marcar campos pendentes como implementados até verificar. Documento define subconjunto suportado, não todos os parâmetros WEG. Na etapa 02, P0001, P0002 e P0806 foram expostos com limitações acima. Consulte o [guia de desenvolvimento](development.md).

---

[Visão geral](../README.md) · [Escopo](scope.md) · [Especificação de parâmetros](parameter-specification.md) · [Modelo comportamental](behavioral-model.md) · [Arquitetura](architecture.md)
