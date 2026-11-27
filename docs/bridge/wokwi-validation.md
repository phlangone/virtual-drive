# Etapa 08.5 — Validação com Wokwi Web gratuito (LAB06)

**Estado:** especificação para implementação e posterior ensaio do usuário.  
**Branch:** feature/wokwi-bridge · PR #11 existente.  
**Base:** API v1, VirtualDriveClient, segurança 08.3 e Quick Tunnel 08.4 validado pelo usuário em 27/11/2026.

## 1. Objetivo e limites

Demonstrar, no Wokwi Web gratuito com ESP32 clássico, um ciclo de leitura/comando do VirtualDrive beta.1 utilizando a biblioteca Arduino existente, HTTPS pelo gateway público, Quick Tunnel e Modbus TCP local. Nenhuma assinatura, licença temporária VS Code, gateway privado, upload pago de biblioteca ou hardware físico obrigatório. Não prometer disponibilidade gratuita perpétua de terceiros. Sem GUI, empacotamento, MQTT, Node-RED, publicação da biblioteca ou release nesta etapa.

Não modificar o núcleo, modelo e protocolos existentes. Preservar o contrato HTTP v1, escopo de escrita, autenticação, expiração e loopback. Não abrir firewall ou expor Modbus. Não iniciar túnel, transmitir credenciais reais ou criar/publicar projeto Wokwi em nome do usuário sem autorização explícita. CI usa testes locais, sem exposição pública. Não fazer merge.

## 2. Gate de segurança embarcada — antes de conectar ao túnel real

A documentação da 08.4 registra pendência para o core Arduino ESP32 3.3.5, ESP-IDF e Mbed TLS 3.6.5, relativa a CVE-2026-49300 e CVE-2026-115490. Investigar nos advisories oficiais, commits de correção e submódulos/builds efetivamente vinculados, verificando aplicabilidade ao cliente TLS. Não inferir correção somente pela versão nominal. Identificar a versão do SDK usada pelo compilador Web do Wokwi (diagnóstico/log de compilação e versões Arduino/IDF/Mbed TLS; quando necessário solicitar evidência ao usuário). Se não for possível confirmar correções na toolchain Web, preparar caminho de firmware compilado localmente com SDK comprovadamente corrigido e verificar se upload de firmware no Wokwi Web está disponível sem pagamento. Se nenhum caminho atender, declarar bloqueio da validação externa, sem contornar TLS.

Selecionar e fixar versão segura compatível, documentar evidência e atualizar CI/compilação da biblioteca somente se necessário. Revalidar testes C++ e regressão Python. Antes do ensaio externo, demonstrar verificação de CA e hostname, inclusive casos negativos de CA incorreta e hostname divergente (teste real controlado sem credenciais reais quando viável; se pendente, roteiro obrigatório). Usar cadeia de confiança efetiva do endpoint com CA obtida de fonte oficial confiável, não certificado folha copiado, não setInsecure, não fallback HTTP. NTP e relógio válidos. Não transmitir token antes de estabelecer TLS verificado.

O gateway público do Wokwi é monitorado conforme sua documentação: usar apenas dados fictícios do simulador e token descartável de sessão curta, nunca credenciais de rede real, dados industriais ou segredos permanentes. Não gravar token/URL de sessão em código, projeto público, firmware compartilhado, histórico ou logs. Entrada de URL e token pelo monitor serial em tempo de execução, sem eco pelo firmware, buffers limitados e limpeza quando possível. A interface Web pode reter entradas; não prometer segredo absoluto, não salvar/compartilhar histórico com credenciais. Encerrar o Bridge para revogá-las após ensaio.

## 3. Distribuição sem dependência paga

Prioridade A: projeto Web Arduino editável com fontes .cpp/.h da VirtualDriveClient como arquivos do sketch (include local) e ArduinoJson 6.21.6 via libraries.txt, ou versão corrigida posterior justificada. Testar suporte real do editor/compilador gratuito a múltiplos arquivos, sem upload de biblioteca personalizada. Manter biblioteca canônica em libraries/VirtualDriveClient/src; gerar cópias por script simples/determinístico, ou solução equivalente documentada com verificação de paridade no CI, evitando divergência de código. Não duplicar uma implementação manual da API nem reduzir segurança para simplificar.

Prioridade B: se arquivos Web ou SDK não forem compatíveis, gerar firmware completo compilado localmente com toolchain corrigida e disponibilizar roteiro para a função oficial Upload Firmware and Start Simulation no Wokwi Web, verificando acesso no plano gratuito. Não assumir que uma função documentada é gratuita sem evidência. Firmware sem credenciais incorporadas; manter fontes editáveis no repositório e instruções reproduzíveis. Preferir A para didática; relatar limitações de B para edição/compilação no navegador. Nenhum caminho depende de publicar Arduino Library Manager ou projeto Wokwi público nesta etapa.

## 4. Laboratório

Criar em labs/06-wokwi/ (ou caminho explícito justificado se houver conflito), com README.md, diagram.json, sketch.ino, libraries.txt e arquivos auxiliares/geração necessários. O PR #10 docs/lab-06-wokwi permanece separado, usa gateway privado e não foi validado: não mesclar, alterar nem fechar sem autorização; documentar que o novo LAB06 é a alternativa gratuita.

ESP32 DevKit clássico, Wokwi-GUEST sem senha, canal 6, gateway público. Serial Monitor 115200, entrada de URL completa HTTPS /api/v1 e token de sessão, configuração de CA pública confiável e sincronização de relógio. Interface da aplicação didática, seções /** ... */, funções agrupadas e comentários PT-BR, identificadores ingleses. Usar VirtualDriveClient, não chamadas HTTP avulsas na aplicação. Adaptar BasicRead e DriveCycle existentes ou oferecer modo de leitura antes de iniciar explicitamente o ciclo. Sem partida por configuração, reset, reconexão ou health. Uma execução por comando explícito; não reenviar escrita após erro.

Sequência LAB05: perfil Pronto para TCP, P0313=1, P0806=5 s inicialmente, P0403=60 Hz; FC03 leitura inicial P0100 e P0005, FC06 P0100/P0101=50, confirmar leitura; FC16 P0684/P0685=[23,4096] direto por 10 s, monitorar P0680/P0681/P0005, confirmar +4096 e 300; FC16 [19,4096] reverso por 12 s, confirmar -4096 e 300; FC06 P0684=18 parada por rampa, monitorar 7 s e confirmar 0/0 e bit 8 de P0680 limpo. Monitoramento periódico após parada enquanto sessão ativa, ou encerramento explícito documentado. Registrar latência e diferença entre relógio simulado e tempo real; watchdog usa tempo do PC. Priorizar intervalo e custo de consultas compatíveis com limite do gateway e do Bridge, sem flood ou retry de escrita. Se 5 s forem insuficientes por latência/velocidade da simulação, diagnosticar e propor ajuste de P0806 explicitamente documentado, sem desabilitar watchdog e sem alteração silenciosa. Não alegar equivalência temporal exata com hardware.

## 5. Ensaios e aceitação

- CI: testes existentes Python Windows/Linux, testes de host C++, compilação dos exemplos e LAB06 para SDK selecionado, consistência das fontes copiadas, análise de ausência de credenciais reais. Testar falha de autorização, framing, ausência de retry e buffers intactos. Se testes de CA/hostname reais não puderem ser executados localmente, relatar pendência e fornecer procedimento seguro.
- Roteiro manual: iniciar beta.1 e servidor Modbus em 127.0.0.1:1502 ID 1, iniciar Bridge --tunnel com TTL de laboratório, verificar HTTPS pelo PC quando necessário, abrir Wokwi Web com plano gratuito, confirmar configuração de build segura, conectar WiFi/NTP/TLS, health e FC03 antes de qualquer comando. Testar token inválido (401 sem movimento), executar ciclo nominal uma vez, registrar diagnóstico RX/TX, telemetria e tempos. Testar encerramento/revogação e perda de comunicação com motor simulado, watchdog configurado e sem nova partida automática; verificar ausência de novas transações, encerrar o túnel e parar simulação. Não usar token real em testes de CA inválida nem publicar credenciais.
- Documentar no README as fronteiras de protocolo: ESP32 utiliza HTTPS/JSON, Bridge converte para Modbus TCP; não é Modbus TCP ponta a ponta. Limitações: gateway público monitorado, Quick Tunnel temporário sem SLA, diferença de relógio e latência, laboratório exclusivamente educacional.
- Entregar implementação pronta para ensaio, relatório de distribuição realmente verificada versus proposta, evidência de SDK/TLS, CI efetivamente executado, instruções curtas PowerShell 5.1/7 e registro experimental pendente. Se acesso ao Wokwi Web gratuito não puder ser verificado no ambiente de desenvolvimento, indicar exatamente os passos que o usuário deverá validar. Não declarar LAB06 aprovado antes da confirmação manual. Etapa 08.6 GUI somente após validação e aprovação do usuário.

## Referências oficiais

- https://docs.wokwi.com/guides/esp32-wifi
- https://docs.wokwi.com/guides/libraries
- https://docs.wokwi.com/guides/esp32
- https://github.com/espressif/arduino-esp32/security/advisories
- https://espressif.github.io/esp-idf-security-dashboard/
- [Quick Tunnel e pendências TLS](cloudflare-tunnel.md)
- [Cliente Arduino](arduino-client.md)
- [LAB05](../../labs/05-modbus-tcp/README.md)
