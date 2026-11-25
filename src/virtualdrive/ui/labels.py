"""Rótulos bilíngues para o subconjunto de enumerações suportadas."""
from virtualdrive.devices.cfw500.catalog import MOTOR_POWER_KW

DI = {0:("Unused","Sem função"),1:("Run/stop","Gira/para"),2:("Enable","Habilita geral"),
      8:("Direction","Sentido de giro"),9:("Local/remote","Local/remoto"),10:("JOG","JOG"),
      14:("Second ramp","Segunda rampa"),20:("Reset","Reset")}
DO = {0:("Unused","Sem função"),2:("Frequency > Fx","Frequência > Fx"),4:("At reference","Na referência"),
      10:("Remote","Remoto"),11:("Running","Em operação"),12:("Ready","Pronto"),
      13:("No fault","Sem falha"),20:("Network word","Palavra de rede"),21:("Forward","Horário"),
      26:("Fault","Falha"),35:("No alarm","Sem alarme"),36:("No fault/alarm","Sem falha/alarme"),
      52:("Reverse","Anti-horário")}
REF = {0:("HMI","IHM"),1:("AI1","AI1"),9:("Serial","Serial"),11:("Ethernet","Ethernet")}
RUN = {0:("HMI","IHM"),1:("DI","DI"),2:("Serial","Serial"),4:("Ethernet","Ethernet")}
JOG = {0:("Inactive","Inativo"),1:("HMI","IHM"),2:("DI","DI"),3:("Serial","Serial"),5:("Ethernet","Ethernet")}
DIR = {0:("Forward","Horário"),1:("Reverse","Anti-horário"),2:("HMI (initial forward)","IHM (inicial horário)"),
       3:("HMI (initial reverse)","IHM (inicial anti-horário)"),4:("DI","DI"),
       5:("Serial (initial forward)","Serial (inicial horário)"),6:("Serial (initial reverse)","Serial (inicial anti-horário)"),
       9:("Ethernet (initial forward)","Ethernet (inicial horário)"),10:("Ethernet (initial reverse)","Ethernet (inicial anti-horário)")}
MODE = {0:("Always local","Sempre local"),1:("Always remote","Sempre remoto"),2:("HMI (initial local)","IHM (inicial local)"),
        3:("HMI (initial remote)","IHM (inicial remoto)"),4:("DI","DI"),
        5:("Serial (initial local)","Serial (inicial local)"),6:("Serial (initial remote)","Serial (inicial remoto)"),
        9:("Ethernet (initial local)","Ethernet (inicial local)"),10:("Ethernet (initial remote)","Ethernet (inicial remoto)")}
STATE = {0:("Ready","Pronto"),1:("Running","Em operação"),2:("Undervoltage","Subtensão"),3:("Fault","Falha"),5:("Configuration","Configuração")}
FAULTS = {21:("Undervoltage","Subtensão"),22:("Overvoltage","Sobretensão"),51:("IGBT overtemperature","Sobretemperatura IGBT"),
          70:("Overcurrent","Sobrecorrente"),72:("Motor overload","Sobrecarga do motor"),
          228:("Serial timeout","Timeout serial"),248:("Ethernet access","Acesso Ethernet"),249:("TCP timeout","Timeout TCP")}
ALARMS = {46:("Motor load","Carga do motor"),50:("Temperature","Temperatura"),128:("Serial timeout","Timeout serial"),
          148:("Ethernet access","Acesso Ethernet"),149:("TCP timeout","Timeout TCP")}
MAPS = {6:STATE,220:MODE,221:REF,222:REF,223:DIR,226:DIR,224:RUN,227:RUN,225:JOG,228:JOG,
        105:{0:("First ramp","Primeira rampa"),1:("Second ramp","Segunda rampa"),2:("DI","DI"),3:("Serial","Serial"),5:("Ethernet","Ethernet")},
        231:{0:("Reference","Referência"),1:("Unused","Sem função")},
        233:{0:("0–10 V / 0–20 mA","0–10 V / 0–20 mA"),1:("4–20 mA","4–20 mA"),2:("Reversed 0–10 V / 0–20 mA","0–10 V / 0–20 mA invertido"),3:("20–4 mA","20–4 mA")},
        251:{0:("Reference","Referência"),1:("Unused","Sem função"),2:("Frequency","Frequência"),5:("Current","Corrente"),8:("Power","Potência"),11:("Torque","Torque"),18:("P0696","P0696"),19:("P0697","P0697"),20:("P0698","P0698")},
        253:{i:(s,s) for i,s in enumerate(("0–10 V","0–20 mA","4–20 mA","10–0 V","20–0 mA","20–4 mA"))},
        310:{i:(str(s),str(s)) for i,s in enumerate((9600,19200,38400))},
        311:{i:(s,s) for i,s in enumerate(("8N1","8E1","8O1","8N2","8E2","8O2"))},
        312:{2:("Modbus RTU","Modbus RTU")},
        313:{0:("No action","Sem ação"),1:("Ramp stop","Parada por rampa"),2:("Disable","Desabilita geral"),3:("Local","Local"),4:("Local with retention","Local com retenção"),5:("Fault","Falha")},
        316:{0:("Inactive","Inativa"),1:("Active","Ativa"),2:("Watchdog","Watchdog")},
        404:{i:(f"{v:g} kW",f"{v:g} kW") for i,v in enumerate(MOTOR_POWER_KW)},
        810:{0:("Static","Estático"),1:("DHCP","DHCP")}}
MAPS.update({a:DI for a in range(263,267)})
MAPS.update({a:DO for a in (275,276)})


def enum_label(address, value, pt=False):
    pair = MAPS.get(address, {}).get(value)
    return pair[int(pt)] if pair else str(value)
