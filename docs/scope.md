# Escopo do produto

**Versão-alvo:** v1.0 · **Estado:** Base de projeto

## Objetivo

Disponibilizar um emulador educacional escravo/servidor do CFW500, de fácil download, priorizando integração em rede em vez de fidelidade elétrica. Uma configuração representativa do inversor e de I/O é suficiente; não é necessário um código comercial de produto nem um módulo plug-in específico.

## Funcionalidades exigidas

- Modbus RTU pela porta serial do computador e adaptador USB–RS485; Modbus TCP pela rede IP. Apenas um transporte ativo por vez. Sem pilha de protocolo própria.
- Leitura/escrita dos parâmetros suportados nos endereços documentados de holding registers, com base zero; respeitar acesso, faixas, escalas e seleção de fontes.
- Gira/para, habilitação geral, sentido, JOG, primeira/segunda rampa, limites, local/remoto e reset; parada rápida sujeita à semântica V/f suportada.
- Motor de indução representativo de 1 cv; telemetria elétrica e mecânica simplificada e determinística, carga ajustável, energia e tempo de operação acumulados.
- Quatro DI, duas DO, uma AI e uma AO; roteamento configurável funcional, não apenas indicadores decorativos.
- Injeção manual de falhas/alarmes, interrupção real de respostas e watchdog automático de comunicação; diagnóstico independente.
- Perfil de fábrica (padrões documentados e dados representativos do motor), perfis DIO/AIO, RTU e TCP (sobrescritas explícitas).
- Editor de parâmetros, monitoramento, terminais virtuais, configuração e registro RX/TX em aplicação desktop. Inglês (en-US) e português brasileiro (pt-BR).
- Distribuição portátil Windows com ambiente de execução incorporado; não exige instalação de Python/Qt. Pode exigir driver do adaptador serial. Linux/macOS futuramente.
- Testes automatizados e exemplos de integração ESP32. Licença MIT do projeto; conformidade com licenças das dependências.

## Política de rede

| Configuração | Requisito |
| --- | --- |
| Endereço de escuta padrão | Loopback; acesso LAN escolhido explicitamente |
| Porta TCP | 502 por padrão; alternativa configurável |
| Clientes TCP simultâneos | Até quatro |
| Configurações Ethernet virtuais | Metadados quando mantidos; não constituem segunda interface |
| Exposição à Internet | Desabilitada por padrão |

> [!IMPORTANT]
> Nunca alterar IP, DHCP, gateway, roteamento, firewall ou configurações da interface de rede do computador.

## Exclusões

PROFIBUS, PROFINET, EtherNet/IP, SoftPLC, PID, controle vetorial, PWM, chaveamento elétrico, funções de segurança, física detalhada do motor, servidor web, integração Wokwi e HIL com FPGA não são requisitos da v1.

## Aceitação

- [ ] Mestre ESP32 físico consegue ler, comandar e monitorar o inversor via RS485.
- [ ] Fluxo TCP equivalente utiliza os registradores de comando Ethernet.
- [ ] Escritas inválidas retornam exceções apropriadas.
- [ ] Seleção de fontes e I/O virtual alteram o comportamento efetivo do inversor.
- [ ] Interrupção de comunicação dispara o watchdog configurado.
- [ ] Pacote portátil executa em uma máquina Windows limpa.

A comparação com inversor físico é desejável, mas ainda não foi concluída.

## Referências

| Manual WEG | Documento | Data |
| --- | --- | --- |
| Manual de programação CFW500 V3.9X | 10006739493/09 | Maio de 2024 |
| Modbus RTU | 10001316347/03 | Março de 2022 |
| Ethernet | 10003256298/03 | Junho de 2025 |

Os manuais são material de referência e não são redistribuídos sob a licença do projeto.

---

[Visão geral](../README.md) · [Escopo](scope.md) · [Parâmetros](parameter-specification.md) · [Modelo comportamental](behavioral-model.md) · [Arquitetura](architecture.md)
