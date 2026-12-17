# VirtualDrive Bridge

O Bridge permite controlar e monitorar o VirtualDrive por HTTP/JSON, inclusive pelo Wokwi Web gratuito. Ele usa Modbus TCP real em loopback; não altera o protocolo ou o núcleo do inversor.

```mermaid
flowchart LR
  C["Cliente HTTP"] -->|HTTPS opcional| T["Quick Tunnel"]
  T -->|HTTP em loopback| B["Bridge"]
  L["Cliente local"] -->|HTTP em loopback| B
  B -->|Modbus TCP| V["VirtualDrive"]
```

## Pela interface gráfica

1. Com o motor parado, aplique **Pronto para TCP**.
2. Em Comunicação, inicie Modbus TCP em 127.0.0.1, Unit ID 1, porta livre (ex.: 1502).
3. Em **Integração externa — Wokwi / IoT**, escolha **Somente local** ou **Cloudflare Quick Tunnel**. A porta HTTP padrão é 8080 e a sessão padrão dura duas horas.
4. Inicie a sessão; para Quick Tunnel, confirme o aviso. O pacote Windows portátil inclui cloudflared. Na execução pelo Python, selecione o binário oficial quando necessário.
5. No modo público, acompanhe o estágio e o tempo decorrido na busca do túnel. Você pode cancelar enquanto o Bridge aguarda o DNS e verifica o alcance HTTPS. Copie a URL (incluindo /api/v1) e o token quando aparecerem. O contador da sessão começa nesse momento.
6. Ao terminar, encerre a sessão. O servidor Modbus continua ativo. Expiração, parada/pausa do Modbus, falha do túnel ou fechamento do aplicativo também revogam a sessão.

## API e biblioteca

Todos os endpoints exigem o cabeçalho Authorization: Bearer seguido do token. A consulta de health não gera tráfego Modbus. As escritas permitidas abrangem rampas (P0100/P0101), frequências mínima e máxima (P0133/P0134) e comando/referência TCP (P0684/P0685). Leia o [contrato HTTP v1](api-v1.md) e a [referência da biblioteca Arduino](../../libraries/VirtualDriveClient/README.md).

## CLI (desenvolvimento)

Com o VirtualDrive TCP ativo e Python 3.11 ou superior:

```sh
python -m pip install -e ".[bridge]"
python -m virtualdrive.bridge --http-port 8080 --modbus-port 1502
```

Para abrir um túnel, acrescente `--tunnel`. O supervisor aceita cloudflared 2026.11.2; obtenha o binário da [release oficial](https://github.com/cloudflare/cloudflared/releases/tag/2026.11.2) e verifique o SHA-256 publicado. Informe `--cloudflared-path CAMINHO` se ele não estiver no PATH. O TTL pode ser ajustado com `--session-ttl 900` (segundos). Ctrl+C revoga e encerra a sessão.

O supervisor não usa configurações de outros túneis existentes; se detectar arquivos de configuração padrão incompatíveis, use um ambiente isolado sem modificar os arquivos do usuário.

## Diagnóstico

No navegador, acrescente /health à URL base: sem token, espera-se HTTP 401 enquanto o Bridge estiver acessível. Para uma consulta autenticada local, no PowerShell:

```powershell
$token = Read-Host "Token temporário"
Invoke-RestMethod -Uri "http://127.0.0.1:8080/api/v1/health" -Headers @{Authorization="Bearer $token"}
Remove-Variable token
```

Se receber 401 com token, confira prazo e credencial; 530 da Cloudflare indica problema de acesso à origem. Um erro sem status HTTP requer verificar Wi-Fi, relógio, TLS e túnel. Nunca repita automaticamente uma escrita sem confirmação.

Para validar a candidata no Windows, siga o [roteiro da beta.3](beta3-validation.md). Para executar o Wokwi, siga o [LAB06](../../labs/06-wokwi/README.md). Para as restrições de rede e TLS, leia [segurança](security.md).
