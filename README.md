# VirtualDrive

Emulador educacional para desktop inspirado no inversor de frequência WEG CFW500. Disponibiliza um subconjunto funcional dos parâmetros do inversor por conexões Modbus RTU ou TCP reais, permitindo que estudantes desenvolvam e testem firmware embarcado, lógica de CLPs e aplicações supervisórias sem um inversor físico.

> [!NOTE]
> **Estado do desenvolvimento.** Integração pela GUI e LAB06 aprovados pelo usuário no Wokwi Web em modo educacional. O ZIP Windows x64 da candidata beta.2 fica nos artefatos do PR #11 para aceitação. A beta.1 publicada continua disponível.

## Funcionalidades e planejamento

- Modbus RTU via USB–RS485 ou Modbus TCP pela rede do computador (um transporte ativo por vez).
- Entradas e saídas virtuais funcionais e injeção de falhas.
- Distribuição portátil Windows x64. A candidata beta.2 inclui o Bridge e o cloudflared, com [guia de início rápido](packaging/START_HERE.md).
- Interface em português brasileiro e inglês.
- Exemplos de integração com ESP32 e sessão opcional para Wokwi / IoT na tela Comunicação.

## Download e feedback

- [Versões](https://github.com/phlangone/virtual-drive/releases): ZIP Windows x64 e SHA-256 quando uma versão for publicada.
- [Relatar um erro ou sugerir uma melhoria](https://github.com/phlangone/virtual-drive/issues/new/choose).
- [Processo de publicação](docs/release-process.md): versionamento, CI/CD, testes e triagem de feedback.

O [roteiro de aceitação do ZIP candidato](docs/release-process.md#aceitação-manual-da-beta2) inclui verificação de SHA-256, uso offline, Bridge local e Quick Tunnel. A publicação da beta.2 depende da aceitação do executável empacotado.

## Laboratórios práticos

Os [laboratórios](labs/README.md) utilizam versões publicadas do VirtualDrive e permitem reproduzir ensaios, registrar evidências e reportar problemas.

## Documentação

| Documento | Conteúdo |
| --- | --- |
| [Escopo do produto](docs/scope.md) | Requisitos, limites e critérios de aceitação |
| [Especificação de parâmetros](docs/parameter-specification.md) | Mapa de registradores, padrões, acesso e escalas |
| [Modelo comportamental](docs/behavioral-model.md) | Equações do motor, estados, I/O e falhas |
| [Arquitetura de software](docs/architecture.md) | Componentes, concorrência, testes e empacotamento |
| [Laboratório Modbus RTU](docs/rtu-lab.md) | Servidor serial e procedimento de teste físico |
| [Transporte Modbus TCP](docs/tcp-transport.md) | Configuração TCP, ciclo de vida e verificação |
| [Integração externa pela GUI](docs/bridge/gui-integration.md) | Sessões locais e Quick Tunnel, estados e validação |
| [Bridge HTTP local](docs/bridge/local-validation.md) | Instalação, execução e ensaio com a beta.1 |
| [Biblioteca Arduino do Bridge](libraries/VirtualDriveClient/README.md) | Cliente ESP32, exemplos e validação da Etapa 08.2 |
| [Interface gráfica](docs/desktop-ui.md) | Bancada virtual, preferências e arquitetura da GUI |
| [Processo de publicação](docs/release-process.md) | Versionamento, CI/CD e feedback |
| [Guia de desenvolvimento](docs/development.md) | Configuração local, testes e estado da implementação |

## Licença

[MIT](LICENSE). As dependências de terceiros mantêm suas respectivas licenças.

## Aviso

Projeto educacional independente, sem vínculo ou endosso da WEG. CFW500 e WEG identificam o produto de referência. O emulador não é um inversor certificado, um sistema de segurança ou um substituto da validação em equipamento físico. Os modelos numéricos são aproximações.
