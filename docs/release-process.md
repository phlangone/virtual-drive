# Processo de publicação

## Política

VirtualDrive usa tags de versão imutáveis. A versão do pacote em pyproject.toml é a fonte única (PEP 440); a tag de distribuição usa formato compatível com SemVer, ex.: 0.1.0b1 → v0.1.0-beta.1. GUI e identificação FC43 leem a versão instalada. Nunca reutilize ou mova tag publicada.

Alvo inicial: beta portátil Windows x64. Extraia ZIP completo e execute VirtualDrive.exe. Sem instalador, Python separado ou configuração automática de rede. Build PyInstaller em diretório mantém DLLs, plugins Qt e avisos. Preferências ficam no perfil do usuário, não na pasta portátil. O ícone vetorial original, inspirado na IHM do CFW500, é incluído como recurso da aplicação e convertido em ICO multirresolução para o executável durante o build.

## CI/CD

- Em push ou PR, Tests executa suíte Windows/Linux.
- Em PR para main, Windows package and release gera ZIP e testa EXE extraído com sessão Qt offscreen. PR também tem verificação Tests independente. Artefato disponível por 14 dias.
- Em execução manual do workflow, executa testes e empacota sem publicar.
- Em push de tag de versão, executa testes completos Windows/Linux, verifica se commit pertence a main, confere versão/tag, gera e testa ZIP extraído Windows, calcula SHA-256 e cria rascunho de release GitHub.
- Apenas job release tem contents: write. PRs não publicam tags.
- Mantenedor revisa rascunho, faz aceitação manual e publica. Essa aprovação evita distribuir binários sem revisão. Se workflow falhar, investigar logs; não publicar rascunho inválido.

## Primeira beta

Após aprovação do CI e merge do PR do pipeline, atualize main localmente e confira Actions:

```bash
git switch main
git pull --ff-only
git tag -a v0.1.0-beta.1 -m "VirtualDrive 0.1.0 beta 1"
git push origin v0.1.0-beta.1
```

Use novo commit/versão e nova tag para corrigir versão publicada. Não mova tags existentes. Reexecução após criar rascunho pode falhar na criação da release; inspecione o rascunho em vez de substituir arquivos silenciosamente.

## Feedback e próximas versões

1. Colete erros reproduzíveis e melhorias no GitHub Issues pelos formulários.
2. Faça triagem, reproduza, priorize, associe milestone/versão e vincule issues ao PR.
3. Implemente em branches de funcionalidade. Inclua testes de regressão, atualize CHANGELOG.md e incremente pyproject.toml antes da próxima tag.
4. Revise e incorpore PRs aprovados. Envie próxima tag, revise rascunho gerado e publique.

Incrementos sugeridos: beta.2 para próxima prévia, 0.1.0 para primeira estável após aceitação, patch para correções compatíveis, minor para funcionalidades compatíveis, major para mudanças incompatíveis após estabilidade. Notas automáticas GitHub complementam histórico revisado.

## Aceitação manual da beta.2

Use o artefato `VirtualDrive-windows-x64` da execução **Windows package and release** vinculada ao [PR #11](https://github.com/phlangone/virtual-drive/pull/11). O download do GitHub Actions contém o ZIP portátil e o checksum. O artefato fica disponível por 14 dias e exige acesso ao repositório. A beta.2 aguarda aprovação antes da tag e da publicação.

1. Em Windows x64 limpo, sem Python ou cloudflared instalados, baixe e extraia o artefato externo. Compare o resultado de `Get-FileHash .\VirtualDrive-v0.1.0-beta.2-windows-x64.zip -Algorithm SHA256` com o `.sha256`.
2. Extraia todo o ZIP interno e execute **VirtualDrive.exe**. Preserve as pastas `_internal` e `tools`. Registre a versão do Windows e qualquer aviso de reputação do binário sem assinatura.
3. Com a máquina offline, valide a bancada, os perfis locais e a operação básica. Troque idioma e tema. Confirme que a aplicação abre sem dependências instaladas à parte.
4. Aplique **Pronto para TCP**, inicie Modbus TCP em `127.0.0.1` com Unit ID 1 e teste **Somente local**. Confira URL, token, solicitação autenticada e encerramento. A aplicação deve manter o TCP ao encerrar apenas o Bridge.
5. Reconecte a internet. Selecione **Cloudflare Quick Tunnel**, mantenha a seleção do executável vazia e inicie a sessão pela GUI. Use a URL e o token no [LAB06](../labs/06-wokwi/README.md) e confirme o ciclo, as leituras e o watchdog.
6. Teste em sessões novas o encerramento manual, expiração, parada e pausa do Modbus e fechamento do aplicativo. No Gerenciador de Tarefas, verifique que o cloudflared iniciado pelo VirtualDrive terminou e registre o desfecho de cada cenário.
7. Anexe resultados e SHA-256 ao PR, com credenciais removidas. Revise o [inventário e as pendências de redistribuição](../packaging/THIRD_PARTY_NOTICES.md) antes de aprovar a publicação.

O teste do executável no runner já verifica o pacote extraído, inclusive a execução offline de `cloudflared --version`. A avaliação em Windows x64 limpo e o Quick Tunnel real exigem um ensaio separado.

## Build local

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[gui,bridge,build]"
.\.venv\Scripts\python.exe packaging/build_windows.py
```

Requer Python 3.11 x64, Go 1.27.4 e acesso às fontes oficiais no build. O script gera o diretório onedir com PyInstaller, usa seus hooks e inclui os caminhos de importação dinâmicos do Uvicorn. Baixa o cloudflared oficial e exige o SHA-256 publicado. O ZIP e o checksum são gravados em `release-assets/`.

O smoke test executa o EXE a partir do ZIP extraído. Verifica GUI, bancada, Modbus em loopback, API local com e sem token, FC03, expiração, revogação, fechamento e localização do cloudflared. O CI de regressão usa subprocessos simulados para testar o ciclo de vida do túnel.

[README](../README.md) · [Guia de desenvolvimento](development.md)
