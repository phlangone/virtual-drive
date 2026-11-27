# Ensaio local da sessão com a beta.1

**Estado:** roteiro para execução manual em Windows PowerShell 5.1 ou PowerShell 7. O usuário dispensou este ensaio manual em 27/11/2026 e aprovou a etapa por CI; roteiro mantido como referência, sem registro de execução.

1. Prepare a beta.1 pelo [roteiro local](local-validation.md). Use o perfil **Pronto para TCP**, `127.0.0.1:1502`, Unit ID 1, P0313 = **1** e P0806 = **5 s**. Mantenha abertas as telas de Diagnóstico e gráfico.
2. Abra um terminal na branch `feature/wokwi-bridge`, com o extra `bridge` instalado. Inicie o Bridge com TTL curto. O prazo começa na inicialização do processo, então deixe o segundo terminal preparado antes de iniciar.

```powershell
.\.venv\Scripts\python.exe -m virtualdrive.bridge --session-ttl 60
```

3. Cole as funções abaixo no segundo terminal. Elas usam o cabeçalho Authorization e não imprimem o token. Evite histórico do clipboard, gravação do terminal ou capturas que incluam a credencial.

```powershell
function Read-BridgeAuth {
    $secret = Read-Host 'Token da sessao' -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        @{ Authorization = 'Bearer ' + [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        $secret.Dispose()
    }
}

function Get-BridgeStatus($Route, $Headers = @{}, $Data = $null) {
    $options = @{
        Uri = "http://127.0.0.1:8080/api/v1/$Route"
        Headers = $Headers
        UseBasicParsing = $true
        MaximumRedirection = 0
        TimeoutSec = 12
        ErrorAction = 'Stop'
    }
    if ($null -ne $Data) {
        $options.Method = 'Post'
        $options.ContentType = 'application/json'
        $options.Body = ConvertTo-Json -InputObject $Data -Compress
    }
    $previousProxy = [System.Net.WebRequest]::DefaultWebProxy
    try {
        if ((Get-Command Invoke-WebRequest).Parameters.ContainsKey('NoProxy')) {
            $options.NoProxy = $true
        } else {
            [System.Net.WebRequest]::DefaultWebProxy = $null
        }
        $response = Invoke-WebRequest @options
        [int]$response.StatusCode
    } catch {
        if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 'sem conexao HTTP' }
    } finally {
        [System.Net.WebRequest]::DefaultWebProxy = $previousProxy
    }
}
```

4. Com o Bridge recém-iniciado, execute o bloco abaixo. Espere 401 sem token, 200 nas duas operações autenticadas e 401 ao vencer o TTL, ainda com HTTP escutando. Observe RX/TX. O giro é iniciado no simulador, e o watchdog deve detectar a falta de telegramas por cinco segundos e parar por rampa. O polling de health não rearma o watchdog.

```powershell
Get-BridgeStatus health
$old = Read-BridgeAuth
Get-BridgeStatus 'modbus/read' $old @{ address = 100; count = 1 }
Get-BridgeStatus 'modbus/write-multiple' $old @{ address = 684; values = @(23, 4096) }

for ($step = 0; $step -lt 65; $step++) {
    $status = Get-BridgeStatus health $old
    if ($status -ne 200) { $status; break }
    Start-Sleep -Seconds 1
}
Get-BridgeStatus 'modbus/read' $old @{ address = 5; count = 1 }
```

5. Encerre o Bridge com Ctrl+C e inicie uma sessão mais longa (`--session-ttl 300`). Com o novo processo ativo, confirme 401 com o token anterior e 200 com o novo, como no bloco abaixo. Encerre o novo processo com Ctrl+C antes de vencer o TTL e confirme que a porta HTTP deixou de responder. A revogação com o HTTP ainda ativo é verificada na suíte automatizada pela chamada interna, e a saída da CLI exercita o encerramento controlado.

```powershell
Get-BridgeStatus health $old
$current = Read-BridgeAuth
Get-BridgeStatus health $current
Read-Host 'Encerre o Bridge com Ctrl+C e pressione Enter' | Out-Null
Get-BridgeStatus health $current
$old.Clear()
$current.Clear()
Remove-Variable old, current
```

Registre os códigos HTTP, a presença ou ausência de RX/TX por fase, o alarme, a parada por rampa e desvios observados. A reação do motor simulado depende da parametrização do watchdog. O ensaio pode ser repetido com o ciclo nominal do [LAB05](../../labs/05-modbus-tcp/README.md) antes de testar a expiração.
