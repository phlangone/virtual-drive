# Transporte Modbus TCP

**Etapa:** 04 — Servidor TCP sem GUI

O adaptador TCP usa o mesmo armazenamento de parâmetros e modelo comportamental do RTU. Não cria segundo mapa nem altera a rede do computador.

## Configuração

| Configuração | Padrão | Significado |
| --- | --- | --- |
| Endereço de escuta | 127.0.0.1 | Apenas loopback; escolher IPv4 existente para acesso LAN |
| Porta | 502 | Porta padrão Modbus TCP; configurável (ex.: 1502) |
| Unit Identifier | 1 | Unidade única configurável, 0–255; política do simulador, não comportamento WEG confirmado |
| Clientes simultâneos | 4 | Conexões adicionais encerradas imediatamente |
| Watchdog | Desabilitado | P0806, resolução provisória 0,1 s |

Não exponha esse protocolo sem autenticação à Internet. P0810–P0819 são metadados virtuais; nunca alteram endereço, rotas, firewall ou DHCP do PC. P0849 reinicia comandos e estado virtual de comunicação, não o socket de escuta.

## Verificação sem GUI

Na raiz do repositório, com pacote instalado em modo editável:

```powershell
.\.venv\Scripts\python.exe -m virtualdrive.cli --mode tcp --tcp-port 1502 --trace
```

Porta 1502 é conveniente para teste local sem privilégios. Cliente no mesmo PC: 127.0.0.1, porta 1502, Unit ID 1. Para cliente externo selecione explicitamente IP LAN existente com `--host`; padrão não é acessível externamente.

| Parâmetro | Operação | Valor |
| --- | --- | --- |
| P0100 | FC06 | 50 (5,0 s) |
| P0684/P0685 | FC16 | [23, 4096] (giro horário, 30 Hz) |
| P0680/P0681 | FC03 | Estado e velocidade normalizada com sinal |
| P0005 | FC03 | Frequência, escala 10 |
| P0684 | FC06 | 22 (parada por rampa) |

RTU usa P0682/P0683; TCP usa P0684/P0685. Escritas do transporte inativo são rejeitadas. FC03, FC06, FC16 e FC43/MEI 14 usam ponte compartilhada. Servidor aceita um Unit ID configurado; requisições divergentes são ignoradas. Escritas broadcast desabilitadas.

## Ciclo de vida e diagnóstico

Adaptadores compartilham loop proprietário, tick, captura limitada de bytes, pausa/retomada e controle de exclusividade. Pare adaptador ativo antes de abrir outro. Adaptador TCP expõe contagem de clientes e método para desconectar todos sem fechar escuta. Pausa descarta requisições sem atualizar watchdog.

Limite de quatro clientes usa ponto de extensão da fábrica de conexões do PyModbus 3.11.4 fixado. Integração específica da versão coberta por testes de comunicação; revalidar ao atualizar. Enquadramento e codificação continuam responsabilidade do PyModbus.

## Limites da verificação

Testes cobrem requisições TCP MBAP no Windows/Linux, identificação, exceções, admissão/reutilização de clientes, dados compartilhados, watchdog e exclusividade. Hardware LAN real e semântica Unit Identifier do CFW500 ainda não validados. Laboratórios de firmware USB direto/RS485/Wi-Fi serão desenvolvidos separadamente.

[Guia de desenvolvimento](development.md) · [Arquitetura](architecture.md)
