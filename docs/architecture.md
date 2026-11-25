# Arquitetura de software

**Revisão:** 0.2 · **Estado:** Base da implementação até a etapa 05

## Tecnologias e restrições

| Camada | Tecnologia |
| --- | --- |
| Linguagem | Python 3 (versão fixada na implementação) |
| Interface desktop | PySide6 / Qt Widgets |
| Modbus RTU/TCP | Servidor PyModbus |
| Enumeração de portas seriais | PySerial |
| Testes | pytest |
| Empacotamento | PyInstaller, diretório portátil Windows |
| CI/CD | GitHub Actions |
| Localização | Rótulos bilíngues (en-US e pt-BR) |

Fixar dependências compatíveis após a prova de conceito. Evitar componentes internos não documentados de bibliotecas e não reimplementar pilhas de protocolo.

Licença MIT do código-fonte; verificar termos LGPL/comerciais do Qt/PySide e avisos de distribuição antes da publicação.

## Estrutura proposta

```text
src/virtualdrive/
  core/             # armazenamento de parâmetros, relógio, interfaces
  devices/cfw500/   # catálogo, inversor, motor, roteamento, I/O, falhas
  protocols/        # adaptadores RTU/TCP, validação, diagnóstico
  controller.py     # sessão da aplicação e snapshots imutáveis
  ui/               # janelas Qt, telas, rótulos bilíngues e temas
  app.py            # ponto de composição da aplicação
tests/              # testes unitários, de comunicação, controlador e GUI offscreen
examples/esp32/
docs/
.github/workflows/
```

## Componentes e responsabilidades

```mermaid
flowchart TD
    UI["Interface desktop"] --> Controller["ApplicationController"]
    Controller --> Store["ParameterStore"]
    Controller --> Drive["DriveModel"]
    Controller --> Transport["Adaptador de transporte ativo"]
    Transport --> Store
    Drive --> Store
    Drive --> IO["VirtualIO"]
    Drive --> Faults["Gerenciamento de falhas / Watchdog"]
    Transport --> RTU["Modbus RTU"]
    Transport --> TCP["Modbus TCP"]
```

RTU e TCP são adaptadores alternativos; apenas um está ativo por vez.

### `ParameterDefinition`

Endereço, rótulos, tipo bruto, escala de engenharia, mínimo/máximo, subconjunto de opções, valor padrão, acesso, restrições de origem, aplicabilidade e referência. O catálogo legível por máquina é a fonte de verdade; gerar tabela de parâmetros e metadados da GUI a partir dele. Não duplicar definições.

### `ParameterStore`

`read_raw(address,count,source)`, `write_raw(address,values,source)`, `read_engineering`, `write_engineering`: validar faixa, mapa esparso, permissões e estado; validação atômica em lote. Gerar erros tipados traduzidos em exceções Modbus. A GUI não escreve valores exclusivos da rede, exceto recursos explícitos de teste/simulação que não se passem pela IHM.

### `DriveModel`

`tick(dt)`, resolução de fontes de comando, transições de estado, rampas, realimentação e cálculos do motor. Sem imports de Qt, serial ou sockets.

### `VirtualIO`

Ajuste de entradas, roteamento de funções e snapshots de saídas; gerenciamento de falhas e watchdog mantêm causa/estado independentes e se comunicam com o modelo.

### `TransportAdapter`

`start(config)`, `stop()`, estado e processamento de requisições; apenas um adaptador ativo; ParameterStore compartilhado; registro RX/TX e telegramas válidos aceitos. Configurações seriais RTU vêm dos parâmetros; endereço de escuta e porta TCP vêm das configurações do computador. Limite de quatro clientes TCP implementado pelo ponto de extensão da versão fixada do PyModbus. FC43 identifica claramente o emulador independente; verificar campos de identificação com a referência.

### `ApplicationController`

Responsável pelo ciclo de vida, seleção exclusiva de transporte, perfis, entradas da simulação, configurações e snapshots imutáveis. Alteração do modo interrompe o servidor anterior antes de novo `start`; tratar erros de porta/endereço e encerrar corretamente.

### `UI`

Tabela de parâmetros com valores brutos e de engenharia, indicadores de origem/permissão, monitoramento, terminais virtuais, controles de simulação/falha, configuração de comunicação e logs temporizados de tamanho limitado. Apenas a thread principal Qt manipula widgets. Sem mutação direta do modelo ou sockets pela GUI.

## Concorrência

Usar um único loop de eventos proprietário em thread de trabalho para tarefas do modelo e protocolo; enfileirar comandos da GUI e publicar snapshots imutáveis por sinais Qt. Serializar transações de registradores e ticks; usar relógio monotônico. Nunca bloquear GUI com I/O do servidor. A integração PyModbus deve demonstrar validação personalizada, endereçamento esparso, watchdog de quadros válidos, mapeamento de exceções e captura de tráfego antes do desenvolvimento da GUI. Evitar consultar estado mutável compartilhado entre threads.

## Persistência

Qt QSettings armazena preferências de interface, geometria da janela e escolhas de conexão do computador. Persistência de parâmetros do inversor adiada; telemetria e falhas de execução não persistem. Reset de fábrica restaura padrões documentados e perfil representativo; perfis prontos são sobrescritas explícitas. Nunca alterar a rede do computador. TCP usa loopback por padrão; usuário escolhe IP LAN ou todas as interfaces com aviso; sem alterações automáticas de firewall.

## Etapas de entrega

1. Verificação do catálogo e testes unitários do modelo; CLI e execução sem GUI.
2. Prova de conceito RTU, loopback ou portas seriais pareadas e aceitação com ESP32 físico; verificação exata de endereços e exceções.
3. Adaptador TCP, testes multicliente e exclusão mútua.
4. GUI funcional, terminais, injeção de falhas, traduções e persistência.
5. Pacote portátil em Windows limpo, documentação, exemplos e checklist de publicação.

## Aceitação / CI

| Camada de testes | Cobertura |
| --- | --- |
| Unitários | Sem GUI ou hardware físico |
| Integração | TCP local e portas seriais virtuais quando disponíveis |
| Hardware | Testes físicos documentados separadamente |
| Protocolo | FC03/06/16/43, endereçamento base zero, dados com sinal, escritas inválidas e somente leitura, endereços/funções não suportados, escrita múltipla |
| Ciclo de vida | Recuperação de watchdog, quatro clientes, troca de modo, conflitos de porta e encerramento |
| GUI | Responsividade, troca de idioma, persistência |
| Empacotamento | Teste básico sem Python ou Qt instalados |

Sem alegações de certificação ou equivalência física.

## Decisões em aberto

PyModbus 3.11.4, PySerial 3.5 e PySide6 6.8.3 opcional estão fixados. Alterações seriais exigem reiniciar o adaptador; FC43 identifica o emulador independente. Comportamento do Unit ID TCP, escala P0806 e calibração do modelo ainda requerem verificação física; consultar especificação de parâmetros. Documentação em português brasileiro; interface bilíngue. Adaptadores web/Wokwi futuros podem reutilizar o núcleo, mas não são exigidos agora.

---

[Visão geral](../README.md) · [Escopo](scope.md) · [Parâmetros](parameter-specification.md) · [Modelo comportamental](behavioral-model.md) · [Arquitetura](architecture.md)
