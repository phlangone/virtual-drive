"""Catálogo representativo do CFW500.

Faixas e padrões são inteiros lógicos antes da codificação de transmissão; a escala
converte para unidades de engenharia. Opções não suportadas são omitidas.
Referências: PG = manual de programação 10006739493/09,
RTU = 10001316347/03, ETH = 10003256298/03.
"""
from virtualdrive.core.parameters import Access, ParameterDefinition, Source

R, W, C, N = Access.READ_ONLY, Access.READ_WRITE, Access.CONFIG, Access.NETWORK
PG = "WEG 10006739493/09"
RTU = "WEG 10001316347/03"
ETH = "WEG 10003256298/03"
BOTH = (Source.RTU, Source.TCP)


def reg(address, en, pt, access, default, minimum=0, maximum=65535,
        *, scale=1, signed=False, choices=(), sources=(), unit="",
        reference=PG + " referência rápida", note=""):
    return ParameterDefinition(address, en, pt, access, default, minimum,
                               maximum, scale, signed, tuple(choices),
                               tuple(sources), unit, reference, note)


def option(address, en, pt, access, default, choices, **kwargs):
    choices = tuple(choices)
    return reg(address, en, pt, access, default, min(choices), max(choices),
               choices=choices, **kwargs)


# Adiados em vez de expostos com codificação presumida.
PENDING = {
    # Não há codificações adiadas neste subconjunto; consultar guia de desenvolvimento.
}

# Enumeração representativa de potência do motor em kW (PG p. 0-15).
MOTOR_POWER_KW = (
    0.12, 0.19, 0.25, 0.37, 0.55, 0.75, 1.10, 1.50,
    2.20, 3.00, 3.70, 4.00, 4.50, 5.50, 7.50, 9.00,
    11.00, 15.00, 18.50, 22.00, 30.00, 37.00, 45.00, 55.00,
    75.00, 93.75, 112.50, 131.25,
)

DIRECTION = (0, 1, 2, 3, 4, 5, 6, 9, 10)
REFERENCE = (0, 1, 9, 11)
RUN = (0, 1, 2, 4)
JOG = (0, 1, 2, 3, 5)
DI = (0, 1, 2, 8, 9, 10, 14, 20)
DO = (0, 2, 4, 10, 11, 12, 13, 20, 21, 26, 35, 36, 52)

CATALOG = (
    # Valores iniciais de telemetria; DriveModel publica valores efetivos.
    reg(1, "Speed reference", "Referência de velocidade", R, 0, scale=10, note="Escala fixa de fábrica: 600 em P0403 Hz"),
    reg(2, "Output speed", "Velocidade de saída", R, 0, scale=10, note="Escala fixa de fábrica: 600 em P0403 Hz"),
    reg(3, "Motor current", "Corrente do motor", R, 0, 0, 4000, scale=10, unit="A"),
    reg(4, "DC link voltage", "Tensão do link DC", R, 0, 0, 2000, unit="V"),
    reg(5, "Output frequency", "Frequência de saída", R, 0, 0, 5000, scale=10, unit="Hz"),
    option(6, "Drive state", "Estado do inversor", R, 0, (0, 1, 2, 3, 5)),
    reg(7, "Output voltage", "Tensão de saída", R, 0, 0, 2000, unit="V"),
    reg(9, "Motor torque", "Torque no motor", R, 0, -10000, 10000, scale=10, signed=True, unit="%"),
    reg(10, "Output power", "Potência de saída", R, 0, scale=10, unit="kW"),
    reg(11, "Power factor", "Fator de potência", R, 0, -100, 100, scale=100, signed=True),
    reg(12, "Digital input state", "Estado das entradas digitais", R, 0, 0, 255),
    reg(13, "Digital output state", "Estado das saídas digitais", R, 0, 0, 31),
    reg(14, "AO1 value", "Valor da AO1", R, 0, 0, 1000, scale=10, unit="%"),
    reg(18, "AI1 value", "Valor da AI1", R, 0, -1000, 1000, scale=10, signed=True, unit="%"),
    reg(43, "Enabled time", "Tempo ativado", R, 0, scale=10, unit="h"),
    reg(44, "Output energy", "Energia de saída", R, 0, unit="kWh"),
    reg(48, "Current alarm", "Alarme atual", R, 0, 0, 999),
    reg(49, "Current fault", "Falha atual", R, 0, 0, 999),
    reg(50, "Last fault", "Última falha", R, 0, 0, 999),
    # Movimento
    reg(100, "Acceleration time", "Tempo de aceleração", W, 100, 1, 9990, scale=10, unit="s"),
    reg(101, "Deceleration time", "Tempo de desaceleração", W, 100, 1, 9990, scale=10, unit="s"),
    reg(102, "Second acceleration time", "Tempo de aceleração da segunda rampa", W, 100, 1, 9990, scale=10, unit="s"),
    reg(103, "Second deceleration time", "Tempo de desaceleração da segunda rampa", W, 100, 1, 9990, scale=10, unit="s"),
    option(105, "Ramp selection", "Seleção de rampa", W, 2, (0, 1, 2, 3, 5)),
    reg(121, "HMI reference", "Referência via HMI", W, 30, 0, 5000, scale=10, unit="Hz"),
    reg(122, "JOG reference", "Referência JOG", W, 50, -5000, 5000, scale=10, signed=True, unit="Hz"),
    reg(133, "Minimum speed", "Velocidade mínima", W, 30, 0, 5000, scale=10, unit="Hz"),
    reg(134, "Maximum speed", "Velocidade máxima", W, 660, 0, 5000, scale=10, unit="Hz"),
    # Configuração de fontes de comando
    option(220, "Local/remote selection", "Seleção local/remoto", C, 2, (0, 1, 2, 3, 4, 5, 6, 9, 10)),
    option(221, "Local reference source", "Fonte da referência local", C, 0, REFERENCE),
    option(222, "Remote reference source", "Fonte da referência remota", C, 1, REFERENCE),
    option(223, "Local direction source", "Fonte de giro local", C, 2, DIRECTION),
    option(224, "Local run source", "Fonte de gira/para local", C, 0, RUN),
    option(225, "Local JOG source", "Fonte de JOG local", C, 1, JOG),
    option(226, "Remote direction source", "Fonte de giro remoto", C, 4, DIRECTION),
    option(227, "Remote run source", "Fonte de gira/para remoto", C, 1, RUN),
    option(228, "Remote JOG source", "Fonte de JOG remoto", C, 2, JOG),
    # I/O
    option(231, "AI1 function", "Função da AI1", C, 0, (0, 1)),
    reg(232, "AI1 gain", "Ganho da AI1", W, 1000, 0, 9999, scale=1000),
    option(233, "AI1 signal", "Sinal da AI1", C, 0, range(4)),
    reg(234, "AI1 offset", "Offset da AI1", W, 0, -1000, 1000, scale=10, signed=True, unit="%"),
    reg(235, "AI1 filter", "Filtro da AI1", W, 0, 0, 1600, scale=100, unit="s"),
    option(251, "AO1 function", "Função da AO1", W, 2, (0, 1, 2, 5, 8, 11, 18, 19, 20)),
    reg(252, "AO1 gain", "Ganho da AO1", W, 1000, 0, 9999, scale=1000),
    option(253, "AO1 signal", "Sinal da AO1", W, 0, range(6)),
    *(option(263 + i, f"DI{i+1} function", f"Função da DI{i+1}", C, default, DI)
      for i, default in enumerate((1, 8, 20, 10))),
    *(option(275 + i, f"DO{i+1} function", f"Função da DO{i+1}", W, default, DO)
      for i, default in enumerate((13, 2))),
    reg(287, "Fx hysteresis", "Histerese Fx", W, 5, 0, 100, scale=10, unit="Hz"),
    reg(288, "Fx threshold", "Velocidade Fx", W, 30, 0, 5000, scale=10, unit="Hz"),
    # Configuração serial e comum de comunicação
    reg(308, "Serial address", "Endereço serial", C, 1, 1, 247, reference=RTU + " p. 11"),
    option(310, "Serial baud rate", "Taxa de comunicação serial", C, 1, (0, 1, 2), reference=RTU + " p. 12"),
    option(311, "Serial byte format", "Configuração dos bytes", C, 1, range(6), reference=RTU + " p. 12"),
    option(312, "Serial protocol", "Protocolo serial", C, 2, (2,), reference=RTU + " pp. 13–14"),
    option(313, "Communication error action", "Ação para erro de comunicação", C, 1, range(6), reference=ETH + " p. 5-1"),
    reg(314, "Serial watchdog", "Watchdog serial", C, 0, 0, 9990, scale=10, unit="s", reference=RTU + " p. 15"),
    option(316, "Serial interface state", "Estado da interface serial", R, 0, range(3), reference=RTU + " p. 16"),
    # Motor representativo, não padrões universais de fábrica
    reg(399, "Motor efficiency", "Rendimento nominal do motor", C, 800, 500, 999, scale=10, unit="%", note="Motor representativo"),
    reg(400, "Rated motor voltage", "Tensão nominal do motor", C, 220, 200, 600, unit="V", note="Motor representativo"),
    reg(401, "Rated motor current", "Corrente nominal do motor", C, 35, 0, 4000, scale=10, unit="A", note="Motor representativo"),
    reg(402, "Rated motor speed", "Rotação nominal do motor", C, 1720, 0, 30000, unit="rpm", note="Motor representativo"),
    reg(403, "Rated motor frequency", "Frequência nominal do motor", C, 60, 0, 500, unit="Hz", note="Motor representativo"),
    option(404, "Rated motor power", "Potência nominal do motor", C, 5, range(28), note="Enumeração WEG de potência; 5 = 0,75 kW"),
    reg(407, "Rated motor power factor", "Fator de potência nominal", C, 80, 50, 99, scale=100, note="Motor representativo"),
    # Dados de processo de rede
    reg(680, "Logical status", "Estado lógico", R, 0, reference=ETH + " pp. 5-2–5-3"),
    reg(681, "Normalized motor speed", "Velocidade em 13 bits", R, 0, -32768, 32767, signed=True, reference=RTU + " pp. 17–18", note="8192 = P0403 Hz"),
    reg(682, "Serial control word", "Palavra de controle serial", N, 0, sources=(Source.RTU,), reference=RTU + " pp. 18–19"),
    reg(683, "Serial speed reference", "Referência de velocidade serial", N, 0, -32768, 32767, signed=True, sources=(Source.RTU,), reference=RTU + " p. 19", note="8192 = P0403 Hz"),
    reg(684, "Ethernet control word", "Palavra de controle Ethernet", N, 0, sources=(Source.TCP,), reference=ETH + " pp. 5-4–5-5"),
    reg(685, "Ethernet speed reference", "Referência de velocidade Ethernet", N, 0, -32768, 32767, signed=True, sources=(Source.TCP,), reference=ETH + " pp. 5-5–5-6", note="8192 = P0403 Hz"),
    reg(695, "Network DO word", "Valor para saídas digitais", N, 0, 0, 31, sources=BOTH, reference=ETH + " p. 5-6"),
    *(reg(696+i, f"Network AO value {i+1}", f"Valor {i+1} para saídas analógicas", N, 0, -32768, 32767, signed=True, sources=BOTH, reference=ETH + " pp. 5-6–5-7", note="32767 = 100%")
      for i in range(3)),
    # Metadados Ethernet; nunca altera a interface de rede do computador.
    option(800, "Ethernet module identification", "Identificação do módulo Ethernet", R, 0, (0, 1), reference=ETH + " p. 5-8"),
    option(801, "Ethernet communication state", "Estado da comunicação Ethernet", R, 0, (0, 1, 2, 3, 4, 5, 7, 8), reference=ETH + " pp. 5-8–5-9"),
    option(803, "Ethernet link rate", "Taxa de comunicação Ethernet", C, 0, range(5), reference=ETH + " p. 5-9", note="Apenas metadados"),
    reg(806, "TCP watchdog", "Watchdog Modbus TCP", C, 0, 0, 655, scale=10, unit="s", reference=PG + " p. 0-21; " + ETH + " pp. 5-9–5-10", note="Segundos provisórios; faixa 0,0–65,5 do manual de programação"),
    option(810, "IP configuration mode", "Modo de configuração IP", C, 1, (0, 1), reference=ETH + " p. 5-10", note="Apenas metadados"),
    *(reg(811+i, f"IP octet {i+1}", f"Octeto IP {i+1}", C, default, 0, 255, reference=ETH + " pp. 5-10–5-11", note="Apenas metadados")
      for i, default in enumerate((192, 168, 0, 14))),
    reg(815, "Subnet CIDR", "CIDR da sub-rede", C, 24, 1, 31, reference=ETH + " pp. 5-12–5-13", note="Apenas metadados"),
    *(reg(816+i, f"Gateway octet {i+1}", f"Octeto gateway {i+1}", C, 0, 0, 255, reference=ETH + " pp. 5-13–5-14", note="Apenas metadados")
      for i in range(4)),
    option(849, "Apply Ethernet configuration", "Atualiza configuração Ethernet", C, 0, (0, 1), reference=ETH + " pp. 5-16–5-17", note="Efeito no ciclo de vida não implementado"),
)
