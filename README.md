# VirtualDrive

Simulador educacional de inversor de frequência inspirado no WEG CFW500, para desenvolver aplicações de automação industrial, sistemas embarcados e IIoT sem um inversor físico.

[Download](https://github.com/phlangone/virtual-drive/releases) · [Manual](docs/user-guide.md) · [Laboratórios](labs/README.md) · [Feedback](https://github.com/phlangone/virtual-drive/issues)

![Bancada do VirtualDrive](docs/images/dashboard.png)

## Funcionalidades

- Bancada virtual com IHM, parametrização, gráfico em tempo real e injeção de falhas.
- Modbus RTU e TCP, entradas e saídas digitais/analógicas e watchdog de comunicação.
- Integração com ESP32 físico, CLPs e aplicações supervisórias.
- Bridge HTTP com sessões temporárias e Quick Tunnel para integração com Wokwi Web.
- Interface em português brasileiro e inglês, temas claro e escuro.

## Comece a usar

1. Baixe o ZIP Windows x64 da [pré-release v0.1.0-beta.3](https://github.com/phlangone/virtual-drive/releases/tag/v0.1.0-beta.3) e confira o SHA-256.
2. Extraia todo o pacote e execute **VirtualDrive.exe**.
3. Escolha um perfil em **Preferências** e explore a Bancada.

O pacote portátil não exige Python. As funcionalidades locais funcionam offline; a integração externa via Quick Tunnel requer internet. A beta.3 inclui o Bridge e o cloudflared integrados à GUI, espera pela disponibilidade do Quick Tunnel e permite ajustar P0133 e P0134 pelo Bridge.

```mermaid
flowchart LR
  H["ESP32 / CLP / supervisório"] <-->|Modbus RTU ou TCP| V["VirtualDrive"]
  W["ESP32 no Wokwi"] <-->|HTTPS| T["Quick Tunnel"]
  T <-->|HTTP local| B["Bridge"]
  B <-->|Modbus TCP local| V
```

## Demonstração — Wokwi

Controle e monitoramento do inversor virtual com um ESP32 simulado.

![Demonstração da integração com Wokwi](docs/images/wokwi-demo.gif)

[Reproduza o exemplo no LAB06](labs/06-wokwi/README.md).

## Laboratórios

Aprenda a usar a [bancada local](labs/01-local-operation/README.md), os [terminais virtuais](labs/02-virtual-io/README.md), [Modbus RTU](labs/03-modbus-rtu-usb/README.md), [RS485](labs/04-modbus-rtu-rs485/README.md), [Modbus TCP](labs/05-modbus-tcp/README.md) e [Wokwi](labs/06-wokwi/README.md).

## Documentação

- [Manual do usuário](docs/user-guide.md) e [guia do Bridge](docs/bridge/README.md).
- [VirtualDriveClient para ESP32](libraries/VirtualDriveClient/README.md) e [API HTTP v1](docs/bridge/api-v1.md).
- [Parâmetros](docs/parameter-specification.md), [modelo comportamental](docs/behavioral-model.md) e [arquitetura](docs/architecture.md).
- [Desenvolvimento](docs/development.md), [contribuições](CONTRIBUTING.md) e [segurança](SECURITY.md).

## Licença

[MIT](LICENSE). As dependências mantêm suas próprias licenças; consulte os [avisos de terceiros](packaging/THIRD_PARTY_NOTICES.md).

Projeto educacional independente, sem vínculo ou endosso da WEG. O CFW500 é o produto de referência. O modelo usa aproximações e um subconjunto de parâmetros; não substitui ensaios em equipamento real, nem constitui dispositivo de segurança certificado.
