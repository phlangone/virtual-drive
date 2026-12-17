# Histórico de alterações

## 0.1.0-beta.3 — pré-lançamento (17/12/2026)

- Quick Tunnel com sondas de prontidão do conector, DNS e HTTPS autenticado antes de liberar as credenciais.
- Quick Tunnel aguarda até quatro minutos pela disponibilidade do mesmo domínio após receber a URL. A busca admite até duas criações e encerra diante de HTTP 429 no provisionamento.
- A GUI indica a etapa, o tempo de espera e os diagnósticos sanitizados. O prazo útil começa após a validação inicial.
- Escrita de P0133 (frequência mínima) e P0134 (frequência máxima) pelo Bridge HTTP v1, com a validação existente do simulador.
- Validação experimental aprovada no Windows. O Quick Tunnel ficou disponível em cerca de dois minutos e a aplicação IIoT funcionou na sessão.

## 0.1.0-beta.2 — pré-lançamento

- Bridge HTTP v1 para Modbus TCP com autenticação por token, sessões temporárias, revogação e expiração.
- Biblioteca ESP32 VirtualDriveClient e LAB06 no Wokwi Web gratuito. Reutilização de conexões HTTPS quando o servidor permite.
- Quick Tunnel e gerenciamento da sessão pela GUI, com URL, token, cópia e temporizador.
- ZIP portátil Windows x64 com Bridge e cloudflared oficial 2026.11.2, inventário de avisos e teste do executável extraído.
- Integração GUI e LAB06 testados no Wokwi Web em modo educacional. A validação TLS com CA continua em investigação.
- Documentação de uso e referência reorganizada; exemplos Arduino simplificados.

## 0.1.0-beta.1 — primeira versão de avaliação

- Armazenamento de parâmetros inspirado no CFW500 e modelo determinístico do inversor e motor.
- Servidores Modbus RTU/TCP, watchdog, diagnóstico e I/O virtual.
- Bancada virtual desktop, IHM local, gráfico em tempo real, edição de parâmetros e injeção de falhas.
- Português brasileiro e inglês; temas claro e escuro.
- Perfis de fábrica, DIO/AIO, RTU e TCP.
- ZIP portátil Windows x64, checksum e fluxo automatizado de publicação.
- Documentação e comentários do projeto em português brasileiro.

Limitações conhecidas: motor representativo e subconjunto de registradores, resolução provisória do P0806, sem equivalência física, decodificação não exaustiva do protocolo, sem arquivos persistentes de parâmetros, binário sem assinatura. Testes de integração física e aceitação em máquina limpa permanecem pendentes.
