# Laboratório Modbus RTU

## Configuração

Na raiz do repositório, instale o projeto (Python 3.11 ou superior):

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m virtualdrive.cli --list-ports
```

Inicie o servidor com adaptador USB–RS485 conectado (substitua COM3 pela sua porta):

```powershell
.\.venv\Scripts\python.exe -m virtualdrive.cli --port COM3 --trace
```

Padrão: endereço 1, 19200 baud, 8E1, watchdog desabilitado, carga mecânica 50%. O perfil RTU Ready seleciona controle serial remoto. Use `--help` para outras configurações. O terminal imprime telemetria a cada segundo. Ctrl+C fecha a porta.

## Conexões físicas

```mermaid
flowchart LR
    PC["PC / VirtualDrive"] --- USB["USB–RS485"]
    USB --- BUS["RS485 A/B + referência"]
    BUS --- TRX["Transceiver RS485 compatível com 3,3 V"]
    TRX --- ESP["ESP32 mestre"]
```

Use conversor com controle automático de direção no PC e transceiver adequado de 3,3 V no ESP32. Identifique o par diferencial conforme os fabricantes, pois os rótulos não são universais, e use referência de sinal conforme o hardware. Termine a linha nas extremidades quando apropriado. Não conecte RS485 A/B diretamente aos GPIOs. Configure UART e temporização DE/RE do ESP32 conforme o servidor. Comece com barramento curto ponto a ponto, um mestre e um servidor.

## Primeiro laboratório

Todos os endereços abaixo são **endereços PDU com base zero**, não números de exibição do tipo 40001.

| Passo | Função | Endereço | Dados / resultado esperado |
| ---: | --- | ---: | --- |
| 1 | FC03 | 100 | Ler 1 registrador; inicial 100 = 10,0 s |
| 2 | FC06 | 100 | Escrever 50 = 5,0 s |
| 3 | FC16 | 682 | Escrever [23, 4096] = giro horário, habilitado, referência 30 Hz |
| 4 | FC03 | 680 | Ler 2 registradores: estado lógico e velocidade normalizada |
| 5 | FC03 | 5 | Ler 1 registrador; frequência sobe até 300 = 30,0 Hz |
| 6 | FC03 | 3 | Ler 1 registrador; corrente simulada, escala 10 |
| 7 | FC06 | 682 | Escrever 22 = parada por rampa |
| 8 | FC03 | 5 | Aguardar frequência zero |

Opcional: configure `--watchdog 2`, acione o inversor, consulte periodicamente e depois interrompa requisições por mais de dois segundos. O inversor deve sinalizar A0128 e parar por rampa com P0313 = 1.

## Implementação do protocolo

PyModbus 3.11.4 implementa enquadramento, CRC, transporte serial e PDUs padrão de requisição/resposta. PySerial 3.5 cuida do acesso e enumeração de portas. Não há pilha Modbus própria. Modelo e processadores de requisição compartilham um loop asyncio; tick de 20 ms atualiza telemetria. O contexto personalizado utiliza endereços exatos com base zero e converte erros de parâmetros em exceções Modbus.

FC03, FC06, FC16 e FC43/MEI 14 estão habilitados. FC43 identifica o emulador independente, não um equipamento WEG genuíno. Outros serviços decodificados retornam exceção 01. Quadros RTU desconhecidos ou indecodificáveis podem ser descartados silenciosamente pelo framer da versão fixada. Endereço broadcast zero e endereços divergentes não recebem resposta; escritas broadcast ficam fora deste laboratório. PyModbus trata CRC inválido. Configurações seriais escritas com servidor aberto são armazenadas, mas só valem após reiniciar adaptador; CLI temporária não persiste configurações entre processos. Pausa/retomada disponível na API e na GUI. Capturas são fluxos limitados de bytes, sem garantia de uma entrada por quadro.

## Validação

- Testes PDU multiplataforma exercitam leituras, escritas, exceções, permissões, endereçamento e atualização do watchdog.
- Teste de pseudoterminal Linux exercita enquadramento serial real, supressão de respostas e endereço incorreto.
- Teste de pseudoterminal ignorado no Windows; o laboratório físico RS485 permanece pendente; consulte [LAB03](../labs/03-modbus-rtu-usb/README.md) para USB/UART e [LAB04](../labs/04-modbus-rtu-rs485/README.md) para RS485.
- PyModbus documenta limitações em barramentos RS485 compartilhados; o simulador contempla um servidor e um mestre. Sem alegação de temporização determinística ou certificação.

Referências: manual WEG Modbus RTU 10001316347/03, seções 3, 5–7; [documentação PyModbus 3.11.4](https://pymodbus.readthedocs.io/en/v3.11.4/).

[Guia de desenvolvimento](development.md) · [Especificação de parâmetros](parameter-specification.md)
