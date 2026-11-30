# Guia de desenvolvimento

O inversor sem GUI responde a comandos de parâmetros e ticks explícitos de simulação. Estão disponíveis servidores RTU/TCP sem GUI e a aplicação desktop opcional Qt Widgets.

## Configuração local

Requer Python 3.11 ou superior. No Windows, na raiz do repositório:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
```

PyModbus e PySerial são instalados pelo projeto. Para a interface desktop e Bridge, instale `python -m pip install -e ".[dev,gui,bridge,bridge-dev]"` e execute `python -m virtualdrive.app`.

## Estrutura

| Módulo | Responsabilidade |
| --- | --- |
| `core/parameters.py` | Definição imutável de parâmetros, validação e codificação de transmissão |
| `core/store.py` | Armazenamento esparso, permissões e escritas atômicas |
| `devices/cfw500/catalog.py` | Catálogo representativo, rótulos bilíngues e referências |
| `devices/cfw500/presets.py` | Perfis de fábrica, terminais e rede |
| `devices/cfw500/drive.py` | Estado, roteamento, rampas, watchdog e publicação de telemetria |
| `devices/cfw500/motor.py` | Aproximação escalar V/f do motor |
| `devices/cfw500/io.py` | Terminais lógicos e condicionamento analógico |
| `controller.py` | Sessão proprietária e snapshots imutáveis |
| `ui/` | Telas Qt Widgets, tema e sinais |
| `app.py` | Ponto de entrada desktop |
| `bridge/` | API HTTP, sessões e Quick Tunnel |
| `protocols/runtime.py` | Ciclo de vida compartilhado, captura e exclusão mútua |
| `protocols/rtu.py` | Transporte serial |
| `protocols/tcp.py` | Transporte TCP e admissão de clientes |
| `tests/test_tcp_wire.py` | Testes de integração por sockets loopback reais |
| `tests/test_parameters.py` | Testes da infraestrutura de parâmetros |
| `tests/test_drive.py` | Testes de aceitação comportamental sem GUI |

O catálogo é a fonte de verdade da implementação. A especificação permanece a base do projeto. Valores padrão dos registradores são iniciais; DriveModel publica valores efetivamente simulados a cada tick.

## Demonstração sem GUI

```powershell
.\.venv\Scripts\python.exe examples/headless_demo.py
```

A demonstração escreve controle e referência RTU, avança o relógio virtual em intervalos de 20 ms, imprime telemetria e para por rampa. Não abre porta serial.

```python
from virtualdrive.core.parameters import Source
from virtualdrive.devices.cfw500.drive import DriveModel
from virtualdrive.devices.cfw500.presets import Preset

drive = DriveModel(Preset.RTU_READY)
drive.write_raw(682, [0x0017, 4096], source=Source.RTU)
for _ in range(250):
    drive.tick(0.02)
print(drive.store.read_raw(681))  # esperado [4096]
```

## Limitações técnicas

- P0314: manual RTU p. 15 indica 0,0–999,0 s, padrão zero e configuração com motor parado. Resolução bruta de 0,1 s.
- P0404: manual de programação p. 0-15 indica código 5 para 0,75 kW. Dados representativos.
- P0001/P0002 usam escala fixa de fábrica (600 em P0403 Hz, uma casa decimal; P0208–P0210 não editáveis). Manual de programação 5-5 e 19-1.
- P0806: faixa 0,0–65,5 do manual de programação, resolução provisória de 0,1 s. Manual Ethernet diverge na notação da faixa; confirmar em hardware.
- IP, gateway e taxa Ethernet são metadados; sem alteração da rede do SO.
- P0849 limpa estado e comandos TCP virtuais em um tick; reinicialização da interface real permanece adiada.
- Roteamento, rampas, I/O, retenção de falhas e watchdog implementados no modelo sem GUI. Apenas notificação explícita de telegrama válido arma/atualiza watchdog; adaptadores fornecem a notificação.
- Exclusividade RTU/TCP garantida pelo DriveModel; usar seus métodos de escrita em vez de escrever diretamente no armazenamento interno.
- Simplificações: parada rápida usa rampa normal; sem modelo separado de roda livre; tensão de alimentação altera telemetria do link DC, mas não gera proteções automáticas; quatro polos fixos; escalas AO de corrente/potência usam dados representativos do motor como aproximação de P0295/P0296. Sem curvas automáticas de proteção elétrica.
- Consultar [RTU](rtu-lab.md) e [TCP](tcp-transport.md) para configuração e verificação sem GUI.

## Verificação e distribuição

Execute `python -m pytest` com os extras instalados. Os workflows do GitHub Actions incluem regressão Windows/Linux, testes Arduino e empacotamento. Consulte o [processo de publicação](release-process.md) para o ZIP Windows e os testes do executável. Não abra túneis públicos em testes automatizados.

Melhorias em aberto: validação TLS no Wokwi, medições de heap/stack e latência real, revisão do middleware do Bridge e da política de versões do cloudflared. Veja [segurança](bridge/security.md).

[Visão geral](../README.md) · [Parâmetros](parameter-specification.md) · [Processo de publicação](release-process.md)
