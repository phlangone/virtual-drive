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

## Aceitação manual

- [ ] Baixar/extrair ZIP real em Windows x64 limpo sem Python.
- [ ] Abrir e inspecionar bancada em 1366×768, ambos idiomas/temas.
- [ ] Verificar operação local, I/O, falhas, todos os perfis e TCP localhost.
- [ ] Verificar RTU/TCP físicos quando houver hardware; declarar validações pendentes.
- [ ] Conferir SHA-256, licenças incluídas e obrigações de código-fonte correspondente (especialmente LGPL Qt).
- [ ] Confirmar visibilidade da distribuição. Releases de repositório privado só acessíveis a autorizados; acesso público é decisão separada.
- [ ] Revisar notas e limitações. Sem certificado de assinatura; possíveis avisos de reputação Windows.

Verificação SHA-256 no PowerShell: `Get-FileHash .\VirtualDrive-v0.1.0-beta.1-windows-x64.zip -Algorithm SHA256`. Comparar com arquivo .sha256 fornecido.

## Build local

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,gui,build]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe packaging/build_windows.py
```

Script executa apenas em Windows x64 e grava em release-assets/. Teste básico do executável empacotado exercita sessão GUI real, gira/para local, ciclo de vida TCP e encerramento da thread, com configurações isoladas e sem hardware. Não substitui teste manual em máquina limpa ou verificação física.

[README](../README.md) · [Guia de desenvolvimento](development.md)
