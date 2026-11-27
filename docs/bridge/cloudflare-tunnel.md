# Etapa 08.4 — Integração Cloudflare Quick Tunnel

**Estado:** aprovada pelo usuário em 27/11/2026 após ensaio HTTPS externo via PowerShell e confirmação de encerramento automático do túnel.  
**Branch:** feature/wokwi-bridge · PR #11 existente.  
**Base:** API v1, biblioteca VirtualDriveClient, segurança e sessões 08.3 aprovada por CI no commit 5b8ab43. Ensaio manual separado dispensado pelo usuário.

## 1. Objetivo e escopo

Implementar gerenciamento opcional do processo cloudflared Quick Tunnel, independente da GUI, usando o Bridge e a sessão existentes. Expor apenas a API HTTP autenticada do emulador através de uma URL HTTPS temporária. Preservar bind HTTP e destino Modbus em 127.0.0.1, porta HTTP padrão 8080 e Modbus 1502. Nenhuma exposição de Modbus, redirecionamento de porta, instalação de serviço, alteração de firewall ou configuração de rede.

Cloudflare é um provedor substituível e um intermediário de confiança para TLS; Quick Tunnel é destinado a desenvolvimento, sem SLA, URL estável ou garantia de gratuidade futura. Não exigir conta, domínio próprio nem credencial de Cloudflare para o caminho Quick Tunnel. Não implementar GUI, Wokwi/LAB06, empacotamento ou publicação de biblioteca nesta etapa. Não alterar núcleo/modelo. Não fazer merge/tag/release.

## 2. Arquitetura e operação

Criar módulo tunnel.py ou equivalente, com interface pequena e independente da GUI, integrável no futuro a um controlador. Proposta de CLI: python -m virtualdrive.bridge --tunnel, com opção --cloudflared-path para binário explícito. Sem flag, comportamento local anterior permanece idêntico. Não baixar/executar automaticamente binário externo nem registrar serviço. Documentar obtenção oficial, versão efetivamente testada, integridade e dependências de plataforma. Verificar disponibilidade/versão antes da exposição; manter versões e origem auditáveis. Não alterar configuração global do cloudflared do usuário; se houver conflito com configuração existente, falhar com orientação, sem renomear arquivos.

Somente iniciar túnel após servidor HTTP local pronto, sessão ativa e decisão explícita do operador. Construir argumentos fixos como array (sem shell), origem HTTP exatamente 127.0.0.1:porta do Bridge e Host de origem local aprovado. Confirmar flags na versão escolhida; exemplo a verificar:

```text
cloudflared tunnel --url http://127.0.0.1:8080 --http-host-header 127.0.0.1:8080
```

Manter Host/peer validation da 08.3. Não aceitar Host externo arbitrário, relaxar autenticação ou confiar em X-Forwarded-* como identidade. Não passar token do Bridge em argumentos, ambiente do subprocesso, URL ou logs. Usar ambiente mínimo apropriado à plataforma, sem encaminhar credenciais desnecessárias. Não habilitar logs debug, atualização automática ou métricas acessíveis externamente; verificar comportamento da versão escolhida. O processo deve ser exclusivamente o subprocesso criado pelo Bridge, não serviço externo existente.

Extrair e validar URL HTTPS de hostname ASCII com sufixo exato .trycloudflare.com, sem userinfo, query, fragmento, porta arbitrária ou caminhos; aceitar somente formato esperado de saída do processo e limitar buffers de stdout/stderr. Tratar ambas as streams sem bloqueio. Apresentar URL base incluindo /api/v1 e token separadamente ao operador, uma vez; não registrar token em logs. Não assumir que a presença da URL significa prontidão. Estados sugeridos: stopped, starting, running, stopping, failed; informar estado e motivo sanitizado. Definir prazo de inicialização (proposta 30 s) e comprovar prontidão HTTP autenticada via HTTPS (health sem telegrama) se e quando teste externo for explicitamente autorizado. Não seguir redirects nem aceitar TLS inválido. URL detectada mas não verificada deve ser distinguida de pronta. Não expor endpoint de administração nem iniciar comandos de motor durante probe.

## 3. Ciclo de vida e falhas

Integrar com SessionManager.wait_invalidated() e ciclo de vida do BridgeServer, no loop proprietário. Na expiração, revogação, Ctrl+C, falha de inicialização do túnel, saída inesperada do filho ou shutdown, invalidar sessão antes de encerrar exposição, conforme aplicável. Coordenar drenagem do Modbus já admitido; não enviar movimento/parada adicional, não gerar keepalive Modbus. Encerrar apenas processo criado pelo Bridge; terminate com prazo limitado, kill como fallback, aguardar saída, fechar pipes e cancelar tarefas sem processos órfãos em encerramentos normais/falhas tratáveis. Tratar Windows e Linux; documentar limite diante de encerramento abrupto do processo pai ou falha do SO. Não prometer encerramento garantido nesses cenários. Não reiniciar túnel nem sessão automaticamente; nova execução explícita gera novo token/URL. Se sessão expirou antes da URL ficar disponível, não publicar URL nem reativar sessão. Manter comportamento local sem túnel.

## 4. Compatibilidade com HTTPS e cliente Arduino

Verificar documentação e implementação da versão do cloudflared. O Host de origem deve ser reescrito pelo agente, não pelo cliente público. O provedor termina TLS; validar certificado/hostname e cadeia confiável na biblioteca ESP32, nunca setInsecure ou fallback HTTP. Documentar como escolher CA de confiança e sincronizar relógio; não fixar certificado de folha ou presumir cadeia permanente. Revisar os advisories aplicáveis ao core ESP32/ESP-IDF/Mbed TLS conforme pendência da 08.3, reportar limites e mudanças justificadas.

Avaliar framing atual do cliente (Content-Length obrigatório, limite de 1 KiB de corpo, 2 KiB de headers, sem chunked/compressão) em face de respostas de proxy, headers adicionais, erros não JSON e redirects. Se necessário, implementar suporte estritamente limitado a HTTP framing adicional, com testes de host para cabeçalhos/corpos truncados, chunked se necessário, tamanho agregado, prazo total de recepção e resposta ambígua de escrita. Não aumentar limites arbitrariamente, não repetir escritas, não seguir redirects, não aceitar compressão sem limite, preservar assinaturas públicas e contrato API v1. Se compatibilidade real depender de túnel externo, preparar teste opt-in e registrar pendência até executá-lo; não afirmar que proxy real foi testado com mocks. Nenhum túnel deve ser aberto pelo Work ou pelo CI sem autorização explícita para exposição externa.

## 5. Testes e critérios de aceitação

- Testes de processo com executável dublê ou injeção de fábrica: argumentos e destino fixos, ausência de segredo, saída fragmentada, URL inválida/duplicada, timeout, saída inesperada, revogação/expiração durante inicialização e execução, cleanup normal e fallback, ausência de início automático, recuperação sem reinício automático. Exercitar Windows/Linux e processo real local simulado quando possível.
- Testar que modo padrão continua loopback, API v1 e segurança não regrediram; health não gera telegrama. Regressão Python e C++/compilação ESP32 no CI, sem rede pública nem credenciais reais.
- Testes de integração locais com proxy simulado para Host e framing; verificar respostas inválidas e escrita incerta sem repetição.
- Documentar roteiro opt-in para o usuário executar após revisão: instalar cloudflared oficial; iniciar beta.1 e Bridge; verificar URL e health via HTTPS com token em header; 401 sem token e com token inválido; leitura P0005 e ciclo LAB05 via HTTP; confirmar Modbus em loopback, expiração/revogação e encerramento do subprocesso, URL anterior indisponível após término (eventual atraso do provedor), token antigo rejeitado. Usar comandos compatíveis com Windows PowerShell 5.1/7, sem token em URL, histórico, prints ou capturas; não desativar TLS. Não executar a partir de CI. Incluir passos de verificação de segurança antes do primeiro acesso, manter teste externo opcional e aguardar autorização.
- Registrar riscos residuais, limitações do Quick Tunnel, compatibilidade de framing real pendente até teste, testes efetivamente executados e condições para avançar à 08.5. CI verde permite revisão, não comprova conectividade externa. Wokwi e ESP32 real com TLS ficam para validação seguinte.

## 6. Referências oficiais

- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
- https://developers.cloudflare.com/tunnel/reference/origin-parameters/
- https://developers.cloudflare.com/tunnel/reference/run-parameters/
- https://github.com/cloudflare/cloudflared/releases
- [Segurança e sessões](security-sessions.md)
- [API v1](api-v1.md)
- [Cliente Arduino](arduino-client.md)

## 7. Implementação e instalação

O supervisor `QuickTunnel` é independente da GUI. A CLI o inicia só após o Uvicorn escutar em loopback, com `--tunnel` e uma sessão ativa. O supervisor valida a versão do executável, lê as duas saídas com limite de 4 KiB por linha e só aceita a URL temporária no formato de tabela do cloudflared. A primeira URL válida é anunciada como **detectada**, com o token em linha separada. Prontidão exige o teste autenticado de health abaixo. A CLI não faz sondagem externa automática.

A versão auditada nesta implementação é **cloudflared 2026.11.2**. O binário oficial Linux x64 foi verificado por SHA-256 e executado somente com `--version` e `tunnel --help`. A execução real do supervisor no Windows e Linux usa um executável dublê no CI. Para outra versão do cloudflared, reavalie flags, saída e localizações de configuração antes de atualizar a versão aceita.

Baixe o binário avulso da [release oficial 2026.11.2](https://github.com/cloudflare/cloudflared/releases/tag/2026.11.2) para o sistema e arquitetura. Compare o SHA-256 com o publicado na release antes de executar. Windows x64 usa `cloudflared-windows-amd64.exe` e `Get-FileHash -Algorithm SHA256`. Linux x64 usa `cloudflared-linux-amd64`, `sha256sum` e `chmod +x`. O executável pode ser chamado pelo nome no PATH ou por caminho explícito. Instale o Bridge com Python 3.11 e `python -m pip install -e ".[bridge]"`.

A CLI recusa configurações padrão do cloudflared encontradas nas pastas de usuário ou sistema documentadas pelo binário. Preserve esses arquivos e use um ambiente separado se houver conflito. O subprocesso recebe ambiente restrito, diretório temporário e configuração YAML vazia. A origem e o Host enviados ao Bridge são sempre `127.0.0.1:<porta HTTP>`. O cloudflared usa porta efêmera de métricas em loopback e inicia com autoupdate e diagnósticos avançados de gerenciamento desativados. A inicialização requer conectividade de saída com a Cloudflare, conforme a [documentação de rede do provedor](https://developers.cloudflare.com/tunnel/setup/).

A espera pela URL é de até 30 s após criar o filho. O comando de versão tem orçamento de 5 s. Expiração, revogação ou Ctrl+C invalidam a sessão antes de sinalizar o filho. A CLI tenta `terminate`, aguarda até 3 s e usa `kill` como fallback, aguardando mais até 3 s. No Linux o agente pode drenar por até 2 s com SIGTERM. No Windows, `terminate` usa a finalização de processo do sistema. A drenagem Modbus já admitida continua sob o Bridge. Uma falha encerra a execução com erro, sem reinício. Em expiração normal o HTTP local pode continuar retornando 401 até Ctrl+C.

## 8. Ensaio HTTPS opcional, após autorização explícita

1. Prepare a [beta.1](local-validation.md) com TCP em `127.0.0.1:1502`, Unit ID 1, P0313 = 1 e P0806 = 5 s. Confira no diagnóstico do sistema que o servidor Modbus está em loopback. Use uma instância de laboratório e mantenha as janelas de diagnóstico da GUI abertas.
2. Confirme o SHA-256 e a versão do executável. Após autorização para exposição temporária, inicie o Bridge com validade curta. Em Windows PowerShell 5.1 ou PowerShell 7:

```powershell
.\.venv\Scripts\python.exe -m virtualdrive.bridge --tunnel --cloudflared-path .\cloudflared-windows-amd64.exe --session-ttl 180
```

3. Em outro terminal, cole o bloco abaixo. Informe a URL anunciada com `/api/v1` e o token pelo prompt oculto. O cliente usa TLS do sistema, HTTP/1.1, sem proxy e sem redirecionamento. A primeira execução verifica health e lê P0005. Os cabeçalhos de framing são observados antes da leitura do corpo.

```powershell
Add-Type -AssemblyName System.Net.Http
$base = (Read-Host 'URL base detectada').Trim()
if ($base -cnotmatch '\Ahttps://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.trycloudflare\.com/api/v1\z') {
    throw 'URL inesperada.'
}
$secret = Read-Host 'Token da sessao' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $secret.Dispose()
}
$handler = New-Object System.Net.Http.HttpClientHandler
$handler.UseProxy = $false
$handler.AllowAutoRedirect = $false
$client = [System.Net.Http.HttpClient]::new($handler)
$client.Timeout = [TimeSpan]::FromSeconds(12)

function Invoke-BridgeCheck($Route, $Bearer, $Data = $null) {
    $method = if ($null -eq $Data) { [System.Net.Http.HttpMethod]::Get } else { [System.Net.Http.HttpMethod]::Post }
    $request = [System.Net.Http.HttpRequestMessage]::new($method, "$base/$Route")
    $response = $null
    try {
        $request.Version = [Version]'1.1'
        [void]$request.Headers.TryAddWithoutValidation('Accept-Encoding', 'identity')
        if ($Bearer) {
            $request.Headers.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer', $Bearer)
        }
        if ($null -ne $Data) {
            $json = ConvertTo-Json -InputObject $Data -Compress
            $request.Content = [System.Net.Http.StringContent]::new($json, [Text.Encoding]::UTF8, 'application/json')
        }
        $response = $client.SendAsync($request, [System.Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult()
        [pscustomobject]@{
            Status = [int]$response.StatusCode
            Length = $response.Content.Headers.ContentLength
            Chunked = $response.Headers.TransferEncodingChunked
            Encoding = $response.Content.Headers.ContentEncoding -join ','
            Body = if ([int]$response.StatusCode -eq 200) {
                $response.Content.ReadAsStringAsync().GetAwaiter().GetResult() | ConvertFrom-Json
            }
        }
    } finally {
        if ($response) { $response.Dispose() }
        $request.Dispose()
    }
}
try {
    # Aguarde brevemente e repita somente health se o provedor ainda estiver iniciando.
    Invoke-BridgeCheck 'health' $null
    Invoke-BridgeCheck 'health' 'token-invalido'
    $health = Invoke-BridgeCheck 'health' $token
    if ($health.Status -ne 200 -or $health.Body.ok -ne $true -or $health.Body.api_version -ne '1') {
        throw 'Prontidão HTTPS ainda não confirmada.'
    }
    $health
    Invoke-BridgeCheck 'modbus/read' $token @{address=5; count=1}
} finally {
    $client.Dispose()
    Remove-Variable token
}
```

4. Espere 401 nos dois primeiros health, 200 com Bearer válido e 200 na leitura. Confirme que health não gerou telegrama. Registre o status, o framing e se houve compressão. Para o ciclo completo, use o [roteiro LAB05 via PowerShell](local-validation.md#ciclo-via-windows-powershell-51-ou-powershell-7), substituindo apenas a origem em `$base` pela URL verificada com HTTPS. Execute o ciclo uma única vez. Se uma escrita ficar incerta, confira telemetria e diagnóstico antes de enviar outro comando.
5. Teste Ctrl+C e, em nova execução, expiração com `--session-ttl 60`. Confira localmente o fim do subprocesso e do tráfego, e externamente que a URL antiga deixou de responder com sucesso. O provedor pode levar algum tempo para atualizar a rota. Reinicie explicitamente e use o token antigo no health da nova URL para confirmar 401, depois valide o novo token. Evite salvar cabeçalhos de requisição e tokens em históricos, capturas ou evidências.

## 9. Framing, TLS e riscos residuais

No modo túnel, o Bridge envia `Cache-Control: no-store, no-transform`, e o Arduino pede `Accept-Encoding: identity`. A recomendação do provedor para preservar Content-Length é [no-transform na origem](https://developers.cloudflare.com/speed/optimization/content/compression/#content-length-header-handling). O cliente também aceita chunked HTTP/1.1 simples. Mantém 1 KiB de JSON decodificado, 2 KiB agregados para cabeçalhos e metadados, prazo de recepção de 9 s e recusa compressão, framing ambíguo, trailers, extensão de chunk e redirecionamentos. Respostas inválidas de proxy preservam incerteza de escrita e não causam reenvio. O framing real da Cloudflare permanece pendente de observação.

Em HTTPS no ESP32, configure o hostname anunciado, sincronize o relógio e use a CA de confiança da cadeia efetivamente apresentada. Obtenha o PEM da CA pelo repositório oficial do emissor ou por uma fonte de confiança do sistema. A cadeia pode mudar. O SDK validado por compilação foi Arduino ESP32 3.3.5, cuja release indica ESP-IDF 5.5.1+. A revisão dos [avisos do ESP-IDF](https://espressif.github.io/esp-idf-security-dashboard/) incluiu Wi-Fi, lwIP e TLS. Os avisos sobre servidor DHCP, WPS, provisionamento e Bluetooth têm superfícies diferentes da aplicação, que usa Wi-Fi estação sem WPS. O pacote de bibliotecas do core aponta para o ESP-IDF `9bb7aa84`, cujo submódulo [Mbed TLS `ffb280b`](https://github.com/espressif/mbedtls/blob/ffb280bb63c78bfec1e1ab55040671768c85c923/include/mbedtls/build_info.h) declara 3.6.5. Os advisories upstream [CVE-2026-49300](https://mbed-tls.readthedocs.io/en/latest/security-advisories/mbedtls-security-advisory-2026-07-x509-ca-bit-forgery-invalid-basicconstraints/) e [CVE-2026-115490](https://mbed-tls.readthedocs.io/en/latest/security-advisories/mbedtls-security-advisory-2026-11-tls-version-confusion/) incluem essa versão. A primeira trata de validação X.509 e a segunda de negociação TLS no cliente sob condições específicas. O número da versão no fork não basta para concluir se há backports ou se a configuração usada é afetada. Para o ensaio externo desta etapa use um cliente de desktop atualizado. Antes de usar o ESP32 em HTTPS externo, confirme as correções ou selecione um SDK corrigido, registre o build efetivamente vinculado e repita os testes de CA e hostname.

A Cloudflare é intermediária de confiança e termina o TLS público. Um Bearer vazado funciona durante a validade da sessão. Os limites locais não garantem proteção contra abuso distribuído. Quick Tunnel não oferece SLA nem URL estável. Encerramento abrupto do pai ou falha do SO pode deixar o filho ativo. Nesse caso, confira e encerre manualmente o processo pertencente ao teste. Em um teste autorizado, confirme o comportamento real de Host, framing, autenticação e encerramento antes de aprovar a 08.5.

## 10. Registro de validação

Em 27/11/2026, o usuário confirmou o funcionamento do túnel, dos testes de autenticação e leitura HTTPS e do ciclo equivalente ao LAB05 (FC03, FC06, FC16, giro direto/reverso e parada). A primeira leitura retornou 503 porque o servidor Modbus não estava iniciado; após iniciá-lo, os dois testes foram aprovados. O token anterior não permitiu confirmar prontidão da nova sessão, conforme esperado; os dois primeiros health sem token/token inválido retornaram 401. O status individual da terceira requisição não foi exibido. O usuário confirmou encerramento automático do subprocesso com TTL de 60 s. Registro qualitativo, sem logs completos, métricas de latência, framing final de sucesso ou prova independente da remoção da rota no provedor. CI aprovado em b7b272a. TLS real no ESP32 e resolução dos advisories do SDK permanecem pendentes antes da 08.5. Não interpretar como certificação de segurança.
