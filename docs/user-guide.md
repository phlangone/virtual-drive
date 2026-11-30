# Manual do usuário

## Instalação

Baixe a [release Windows x64](https://github.com/phlangone/virtual-drive/releases), verifique o SHA-256 e extraia todo o ZIP. Execute VirtualDrive.exe sem mover o arquivo isoladamente. Preserve as pastas que acompanham o executável. O pacote não exige Python e não é assinado digitalmente. Não desative as proteções do Windows.

## Bancada

Bancada desktop compacta com IHM funcional estilizada inspirada no CFW500, grandezas do motor em tempo real, gráfico de 5/10/30/60/120 segundos, terminais virtuais e controles de falhas. Iniciar/parar/interromper servidor utiliza a configuração da tela Comunicação. A IHM só habilita comandos permitidos pela parametrização ativa; não sobrepõe o controle por rede.

O gráfico utiliza frequência/referência com sinal no eixo esquerdo e corrente no direito. A escala automática de frequência acrescenta pelo menos 15% de margem acima dos picos positivos e abaixo dos negativos (mínimo 1 Hz), com divisões arredondadas. O histórico limitado é amostrado aproximadamente a cada 100 ms. O modelo continua determinístico, com passos de integração de aproximadamente 20 ms.

Rótulos dos terminais na bancada são neutros (DI1–DI4, DO1–DO2, AI1, AO1). Passar o mouse exibe a função configurada e o número do parâmetro; o rótulo visível independe do perfil.

## Outras telas

- **Parâmetros:** catálogo completo do subconjunto, filtro por grupo/busca, valor de engenharia e palavra bruta, acesso, opções suportadas, faixas e referências. Edições explícitas passam pelo loop proprietário e são rejeitadas quando não permitidas.

![Editor de parâmetros](images/parameters.png)

- **Comunicação:** porta/endereço/taxa/formato RTU ou endereço/porta/Unit ID TCP. Configurações seriais aplicadas ao iniciar servidor; alterações podem exigir reinício. Selecionar protocolo não altera fontes de comando. Aplicar perfil RTU/TCP em Preferências ou configurar manualmente. Exposição em rede exige confirmação.
- **Diagnóstico:** captura RX/TX limitada, palavras de controle/estado bit a bit e histórico de alarmes/falhas da sessão. Entradas de captura são blocos brutos, não quadros decodificados. Histórico amostra transições, não é registro exaustivo do equipamento.
- **Preferências:** troca imediata entre português brasileiro/inglês, temas claro/escuro e perfis de fábrica, DIO/AIO, RTU e TCP. Perfis substituem a configuração após confirmação, com servidor e motor parados.

### Pronto para DIO/AIO (I/O Ready)

Modo remoto fixo; não exige servidor Modbus. DI1 gira/para, DI2 sentido (ON horário, OFF anti-horário), DI3 reset, DI4 JOG, AI1 referência 0–10 V (0 V = P0133; 10 V = P0134), AO1 realimentação da frequência absoluta de saída 0–10 V relativa a P0134. DO1 indica ausência de falha e DO2 frequência acima de Fx (P0288, com histerese). Entradas iniciam inativas. IHM exibe telemetria sem sobrepor comandos dos terminais. Primeira rampa selecionada. Perfil didático, não perfil de fábrica WEG.

Preferências, geometria e escolhas de conexão persistem via Qt QSettings. Parâmetros e telemetria permanecem na sessão; importação/exportação persistente e decodificação exaustiva adiadas. Nomes dos parâmetros e opções suportadas são bilíngues; notas do catálogo e referências são apresentadas em português, independentemente do idioma selecionado. Mensagens de exceções de baixo nível podem permanecer em inglês.

## Comunicação e integração externa

Em Preferências, aplique **Pronto para RTU** ou **Pronto para TCP**, com o motor e o servidor parados. Configure o transporte em Comunicação e clique em **Iniciar servidor**. Apenas um transporte Modbus pode estar ativo por vez. Use os roteiros [RTU](rtu-lab.md) e [TCP](tcp-transport.md) para detalhes de configuração.

Para Wokwi, a partir da beta.2, use TCP em 127.0.0.1, Unit ID 1 e uma porta livre (por exemplo 1502). Em **Integração externa — Wokwi / IoT**, selecione o modo local ou Quick Tunnel, escolha a duração e inicie a sessão. A URL e o token são temporários. Consulte o [guia do Bridge](bridge/README.md) e o [LAB06](../labs/06-wokwi/README.md).

![Configuração Modbus TCP e integração externa](images/communication.png)

## Limitações

O simulador representa um subconjunto do CFW500 com modelo escalar aproximado de motor. Não implementa controle vetorial, PWM de potência, PID, PROFIBUS, PROFINET, EtherNet/IP ou funções de segurança. Não altera IP, DHCP, gateway, roteamento ou firewall do computador. Modbus TCP não tem autenticação própria; não o exponha à internet.

A equivalência com equipamento físico não está demonstrada. Consulte [parâmetros](parameter-specification.md), [modelo comportamental](behavioral-model.md) e [laboratórios](../labs/README.md).

## Referências

Manuais WEG: programação CFW500 V3.9X (10006739493/09, maio de 2024), Modbus RTU (10001316347/03, março de 2022) e Ethernet (10003256298/03, junho de 2025). Os manuais não são redistribuídos sob a licença do projeto.
