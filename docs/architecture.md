# Arquitetura de software

O núcleo Python é independente de GUI e transporte. O catálogo CFW500 é a fonte de verdade dos registradores, suas escalas, permissões e referências.

```mermaid
flowchart TD
    UI["Qt Widgets / thread principal"] <-->|Sinais e comandos| W["Worker asyncio"]
    W --> S["Session / controller.py"]
    S --> D["DriveModel"]
    D --> P["ParameterStore / catálogo"]
    D --> I["VirtualIO / motor / watchdog"]
    S --> A["Adaptador RTU ou TCP"]
    A --> D
    W --> B["BridgeService"]
    B --> HTTP["FastAPI / Uvicorn"]
    HTTP --> M["Cliente Modbus TCP"]
    M -->|Loopback| A
    B --> T["QuickTunnel / cloudflared"]
```

## Componentes

| Componente | Responsabilidade |
| --- | --- |
| `core/` | Definições imutáveis, armazenamento esparso, validação e escritas atômicas |
| `devices/cfw500/` | Catálogo, perfis, roteamento de comandos, motor, I/O, alarmes e watchdog |
| `protocols/` | Adaptadores PyModbus RTU/TCP, ciclo de vida, diagnóstico RX/TX e exclusividade |
| `controller.py` | Sessão proprietária, comandos e snapshots imutáveis |
| `ui/`, `app.py` | PySide6/Qt Widgets, bancada, telas, temas e idiomas |
| `bridge/` | API HTTP, sessões, conversão Modbus TCP e supervisor do Quick Tunnel |
| `libraries/VirtualDriveClient/` | Cliente síncrono ESP32 para a API |
| `tests/`, `packaging/` | Testes de regressão e pacote Windows x64 |

O modelo avança por ticks de aproximadamente 20 ms. O armazenamento valida endereçamento, escalas, acesso e restrições de origem. Os adaptadores compartilham o modelo e só um transporte fica ativo. PyModbus cuida do protocolo; PySerial cuida da porta serial. FC43 identifica o emulador independente.

## Concorrência e persistência

Qt manipula widgets apenas na thread principal. O worker possui um loop asyncio que processa comandos da GUI, modelo, adaptadores e serviço do Bridge; publica snapshots imutáveis por sinais. O Bridge encaminha requisições pela conexão Modbus TCP real em loopback. O subprocesso cloudflared é opcional. O encerramento revoga a sessão, fecha seus recursos e então encerra o transporte e o worker.

QSettings conserva preferências, geometria e configurações de conexão. Parâmetros, telemetria, falhas e credenciais temporárias não são persistidos pelo aplicativo. Perfis são sobrescritas explícitas. Não há alteração de rede do sistema operacional.

## Testes e limites

A suíte pytest cobre parâmetros, modelo, protocolo, sockets reais em loopback, ciclo de vida, segurança e Qt offscreen em Windows/Linux. O CI Arduino verifica a biblioteca e compila os exemplos. O empacotamento usa PyInstaller onedir e testa o executável extraído. A comparação física com o CFW500 é limitada; consulte [modelo](behavioral-model.md) e [parâmetros](parameter-specification.md).

[Desenvolvimento](development.md) · [Bridge](bridge/README.md)
