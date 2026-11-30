# Interface gráfica

**Etapas 05 e 08.6** — Bancada virtual e integração externa

Instalar e executar a GUI desktop (Python 3.11 ou superior):

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,gui]"
.\.venv\Scripts\python.exe -m virtualdrive.app
```

A CLI `virtualdrive` permanece inalterada; `virtualdrive-gui` é um ponto de entrada adicional. PySide6 6.8.3 está fixado como dependência opcional.

## Bancada

Bancada desktop compacta com IHM funcional estilizada inspirada no CFW500, grandezas do motor em tempo real, gráfico de 5/10/30/60/120 segundos, terminais virtuais e controles de falhas. Iniciar/parar/interromper servidor utiliza a configuração da tela Comunicação. A IHM só habilita comandos permitidos pela parametrização ativa; não sobrepõe o controle por rede.

O gráfico utiliza frequência/referência com sinal no eixo esquerdo e corrente no direito. A escala automática de frequência acrescenta pelo menos 15% de margem acima dos picos positivos e abaixo dos negativos (mínimo 1 Hz), com divisões arredondadas. O histórico limitado é amostrado aproximadamente a cada 100 ms. O modelo continua determinístico, com passos de integração de aproximadamente 20 ms.

Rótulos dos terminais na bancada são neutros (DI1–DI4, DO1–DO2, AI1, AO1). Passar o mouse exibe a função configurada e o número do parâmetro; o rótulo visível independe do perfil.

## Outras telas

- **Parâmetros:** catálogo completo do subconjunto, filtro por grupo/busca, valor de engenharia e palavra bruta, acesso, opções suportadas, faixas e referências. Edições explícitas passam pelo loop proprietário e são rejeitadas quando não permitidas.
- **Comunicação:** porta/endereço/taxa/formato RTU ou endereço/porta/Unit ID TCP. Configurações seriais aplicadas ao iniciar servidor; alterações podem exigir reinício. Selecionar protocolo não altera fontes de comando. Aplicar perfil RTU/TCP em Preferências ou configurar manualmente. Exposição em rede exige confirmação.
- **Diagnóstico:** captura RX/TX limitada, palavras de controle/estado bit a bit e histórico de alarmes/falhas da sessão. Entradas de captura são blocos brutos, não quadros decodificados. Histórico amostra transições, não é registro exaustivo do equipamento.
- **Preferências:** troca imediata entre português brasileiro/inglês, temas claro/escuro e perfis de fábrica, DIO/AIO, RTU e TCP. Perfis substituem a configuração após confirmação, com servidor e motor parados.

### Pronto para DIO/AIO (I/O Ready)

Modo remoto fixo; não exige servidor Modbus. DI1 gira/para, DI2 sentido (ON horário, OFF anti-horário), DI3 reset, DI4 JOG, AI1 referência 0–10 V (0 V = P0133; 10 V = P0134), AO1 realimentação da frequência absoluta de saída 0–10 V relativa a P0134. DO1 indica ausência de falha e DO2 frequência acima de Fx (P0288, com histerese). Entradas iniciam inativas. IHM exibe telemetria sem sobrepor comandos dos terminais. Primeira rampa selecionada. Perfil didático, não perfil de fábrica WEG.

Preferências, geometria e escolhas de conexão persistem via Qt QSettings. Parâmetros e telemetria permanecem na sessão; importação/exportação persistente e decodificação exaustiva adiadas. Nomes dos parâmetros e opções suportadas são bilíngues; notas do catálogo e referências são apresentadas em português, independentemente do idioma selecionado. Mensagens de exceções de baixo nível podem permanecer em inglês.

## Integração externa — Wokwi / IoT

A tela Comunicação oferece um Bridge HTTP local e um modo Quick Tunnel. A sessão exige Modbus TCP ativo em `127.0.0.1`, Unit ID 1. A porta HTTP padrão é 8080 e a duração padrão é duas horas. No modo público, confirme o aviso e selecione o executável cloudflared se ele estiver fora do PATH.

A seção apresenta o prazo da sessão e permite copiar URL e token temporários. A URL do túnel vem acompanhada do estado de alcance HTTPS ainda não verificado. Instale o extra `bridge` em conjunto com `gui` para habilitar o gerenciamento. [Instalação, ciclo de vida e validação manual](bridge/gui-integration.md)

## Concorrência

Qt manipula widgets na thread principal. Uma thread dedicada com asyncio executa Session, DriveModel, adaptadores e relógio ocioso. Sinais Qt enfileirados carregam snapshots imutáveis; comandos são enfileirados para o proprietário, sem mutação direta do armazenamento pelos widgets. Encerramento revoga a sessão externa, aguarda o fechamento do Bridge e do túnel e então fecha o transporte ativo. Nenhuma configuração da rede é alterada.

## Validação

CI instala extras da GUI e executa testes existentes de protocolo/modelo, integração da sessão e testes básicos Qt em modo offscreen no Windows e Ubuntu. Testes offscreen verificam navegação, ações, tema, idioma e encerramento da thread; aceitação visual em tela real 1366×768, acessibilidade, hardware e empacotamento permanecem pendentes.

[Arquitetura](architecture.md) · [Guia de desenvolvimento](development.md)
