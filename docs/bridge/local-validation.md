# Bridge HTTP local — instalação e ensaio com a beta.1

O Bridge executa em um processo separado e encaminha leituras e escritas HTTP ao servidor Modbus TCP do VirtualDrive. O [contrato HTTP v1](api-v1.md) define rotas, limites e respostas. Para o ensaio abaixo, mantenha os dois serviços em `127.0.0.1`.

## Instalação do Bridge

Use o código da branch `feature/wokwi-bridge` e Python 3.11. Na raiz do repositório:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[bridge]"
.\.venv\Scripts\python.exe -m virtualdrive.bridge
```

No Linux:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[bridge]'
.venv/bin/python -m virtualdrive.bridge
```

A CLI escuta em `127.0.0.1:8080` e usa `127.0.0.1:1502` com Unit ID 1. As opções `--http-port` e `--modbus-port` ajustam as portas na inicialização. A CLI mostra o token uma vez no terminal. Copie-o para o cliente local e descarte-o ao encerrar o processo com Ctrl+C. A sessão dura até 2 h por padrão. Consulte a [validação de expiração e revogação](security-validation.md) para usar `--session-ttl`.

O extra `bridge` fixa FastAPI 0.165.0, Uvicorn 0.54.0 e Pydantic 2.14.4, instalados em ambiente limpo com Python 3.11. O cliente utiliza o PyModbus 3.11.4 do projeto, inclusive `device_id` e `count` como argumentos nomeados. O extra `bridge-dev` acrescenta HTTPX 0.28.1. Para executar a suíte do Bridge, instale `.[bridge,bridge-dev,dev]` e rode `python -m pytest -q tests/bridge` com o Python do ambiente virtual.

## Preparação da release beta.1

1. Abra a [release v0.1.0-beta.1](https://github.com/phlangone/virtual-drive/releases/tag/v0.1.0-beta.1). Com motor e servidor parados, aplique o perfil **Pronto para TCP** em Preferências.
2. Em Comunicação, selecione **Modbus TCP**, endereço **127.0.0.1**, porta **1502** e Unit ID **1**. Inicie o servidor.
3. Em Parâmetros, confira P0313 = **1** (parada por rampa) e P0806 = **5 s**. Abra Diagnóstico para observar RX/TX e habilite o gráfico com janela de 60 s.
4. Abra outro terminal no mesmo computador para o cliente HTTP. Use os valores esperados do [LAB05](../../labs/05-modbus-tcp/README.md) como comparação.

## Ciclo via Windows PowerShell 5.1 ou PowerShell 7

Cole o bloco completo abaixo em outro terminal. O token entra pelo prompt oculto e é enviado pelo cabeçalho HTTP Authorization, sem depender dos parâmetros de autenticação introduzidos nas versões recentes do PowerShell. As leituras periódicas de P0680/P0681 e P0005 mantêm a comunicação durante as rampas.

O script usa somente HTTP local em 127.0.0.1, sem seguir redirecionamentos. No PowerShell 7, desativa o proxy por requisição; no Windows PowerShell 5.1, desativa temporariamente o proxy padrão do processo e restaura a configuração ao terminar. Não reutilize este procedimento com um endereço externo sem HTTPS.

```powershell
$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:8080/api/v1'
$token = Read-Host 'Token da sessão do Bridge' -AsSecureString
$headers = @{}
$httpOptions = @{
    UseBasicParsing = $true
    TimeoutSec = 15
    MaximumRedirection = 0
}
$legacyProxy = -not (Get-Command Invoke-RestMethod).Parameters.ContainsKey('NoProxy')
$previousProxy = $null

function Post-Bridge($route, $data) {
    Invoke-RestMethod @httpOptions -Method Post -Uri "$base/modbus/$route" `
        -Headers $headers -ContentType 'application/json' `
        -Body ($data | ConvertTo-Json -Compress)
}

function Read-Drive($address, $count = 1) {
    (Post-Bridge 'read' @{address = $address; count = $count}).values
}

function Watch-Drive($phase, $seconds = 7) {
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt $seconds) {
        $status, $raw = Read-Drive 680 2
        $feedback = if ($raw -ge 32768) { $raw - 65536 } else { $raw }
        [pscustomobject]@{
            Fase = $phase
            Segundos = [math]::Round($timer.Elapsed.TotalSeconds, 2)
            P0680 = '0x{0:X4}' -f $status
            P0681 = $feedback
            P0005 = (Read-Drive 5)
        }
        Start-Sleep -Milliseconds 500
    }
}

try {
    # Cabeçalho Bearer compatível com PowerShell 5.1 e 7.
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($token)
    try {
        $headers['Authorization'] = 'Bearer ' +
            [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }

    # Evita encaminhar o token por um proxy configurado no computador.
    if ($legacyProxy) {
        $previousProxy = [System.Net.WebRequest]::DefaultWebProxy
        [System.Net.WebRequest]::DefaultWebProxy = $null
    } else {
        $httpOptions['NoProxy'] = $true
    }

    Invoke-RestMethod @httpOptions -Uri "$base/health" -Headers $headers
    'P0100 inicial: {0}' -f (Read-Drive 100)
    Post-Bridge 'write' @{address = 100; value = 50}
    Post-Bridge 'write' @{address = 101; value = 50}
    'P0100/P0101 após escrita: {0}' -f ((Read-Drive 100 2) -join ', ')

    Post-Bridge 'write-multiple' @{address = 684; values = @(23, 4096)}
    Watch-Drive 'giro direto'
    Post-Bridge 'write-multiple' @{address = 684; values = @(19, 4096)}
    Watch-Drive 'giro reverso'
    Post-Bridge 'write' @{address = 684; value = 18}
    Watch-Drive 'parada por rampa'
} finally {
    if ($legacyProxy) {
        [System.Net.WebRequest]::DefaultWebProxy = $previousProxy
    }
    $headers.Clear()
    $token.Dispose()
    Remove-Variable token, headers
}
```

O cabeçalho de autenticação precisa existir em memória durante o envio HTTP. O token não é escrito no histórico de comandos nem em arquivos. Encerre o Bridge ao terminar o ensaio para revogá-lo.

Se o ciclo for interrompido, confira o estado do motor na GUI. Se uma resposta incluir `write_outcome: "unknown"`, consulte P0684/P0685, a telemetria e o Diagnóstico antes de decidir se deve emitir outro comando.

## Conferência e registro

| Passo | Resultado esperado | Diagnóstico esperado |
| --- | --- | --- |
| Health antes da primeira leitura | HTTP 200, estado `unknown` | Nenhum telegrama |
| Leitura inicial e ajuste de rampas | P0100/P0101 retornam 50 após as escritas, equivalente a 5 s | Identificação FC43 antes do primeiro FC03 e um FC06 por escrita |
| Giro direto | P0681 = +4096 e P0005 = 300 após a rampa | Um FC16 para P0684/P0685 |
| Giro reverso | P0681 = −4096 e P0005 = 300 após a rampa | Um FC16 para P0684/P0685 |
| Parada por rampa | P0681 e P0005 chegam a zero | Um FC06 para P0684 e os FC03 de monitoramento |
| Health com o servidor TCP parado | HTTP 200, último estado conhecido | Nenhum telegrama. A próxima operação de registradores deve falhar com destino indisponível |

Para verificar o watchdog, execute a etapa de giro direto separadamente e, em seguida, consulte só o health por mais de 5 s. Observe o alarme de comunicação e a parada por rampa na GUI, sem tráfego de registradores. A próxima leitura válida pode limpar o alarme. Confirme pelo gráfico que essa leitura não provoca uma nova partida.

Registre a versão, hora do ensaio, valores de P0100/P0101 e de P0680/P0681/P0005 em cada fase, evidência RX/TX e desvios. O usuário confirmou a execução bem-sucedida dos testes com a beta.1 e o roteiro corrigido (commit `5680c15`), em 26/11/2026. Validação qualitativa; valores individuais, capturas RX/TX e testes adicionais de watchdog não foram detalhados.

## Prazos e estado da conexão

Uma requisição de registradores tem orçamento de até **7,25 s** no Bridge, composto por 1 s para receber o corpo, 250 ms de admissão Modbus e até 2 s em cada fase de conexão, identificação e operação. Em uma conexão verificada, só a operação de registradores precisa de I/O Modbus. Os prazos se referem ao processamento da requisição após os cabeçalhos HTTP.

Há um limite global de 10 requisições/s, com burst de 20, e outro igual para tentativas rejeitadas por Host ou autenticação. No máximo oito requisições autenticadas ficam em processamento, com uma única transação Modbus ativa. As escritas aceitas no HTTP são limitadas a P0100, P0101, P0684 e P0685. A confirmação recebida do destino indica a escrita dos registradores; observe a telemetria para determinar o efeito no motor.

O health informa o último estado observado. Quando não há uma resposta decodificável entregue pelo PyModbus até o prazo, o Bridge retorna `modbus_timeout`. Um PDU recebido com identidade ou conteúdo inesperado gera `invalid_modbus_response`. Uma falha durante a escrita fecha a conexão quando há incerteza, e a próxima operação independente pode abrir outra conexão. A reação à perda de comunicação segue a parametrização do watchdog do VirtualDrive.
