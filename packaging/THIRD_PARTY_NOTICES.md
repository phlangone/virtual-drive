# Avisos de terceiros — distribuição portátil Windows

O VirtualDrive é licenciado sob MIT. Os componentes de terceiros permanecem sob os termos próprios. Use `licenses/inventory.txt` para ver as versões e a coleta de avisos de cada build. `licenses/packaged-files.txt` registra os arquivos externos do pacote onedir. A listagem recursiva do arquivo PyInstaller fica em `licenses/frozen-modules.txt`.

| Componente | Origem e termos de referência |
| --- | --- |
| Python 3.11 x64 | Licença PSF e avisos incluídos no texto da versão. [Código-fonte do CPython](https://www.python.org/downloads/source/) |
| PySide6, Qt e Shiboken 6.8.3 | Termos de código aberto variam por componente. O build inclui textos da pasta LICENSES do Qt for Python e os textos GPL/LGPL do QtBase. [PySide6 e Shiboken](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.8.3-src/) · [Qt 6.8.3](https://download.qt.io/official_releases/qt/6.8/6.8.3/single/) · [Obrigações LGPL/GPL do Qt](https://www.qt.io/development/open-source-lgpl-obligations) |
| PyInstaller 6.16.0 e hooks | GPL com exceção de distribuição do bootloader conforme os termos do projeto. Metadados e licenças dos hooks ficam no inventário do build. [PyInstaller](https://github.com/pyinstaller/pyinstaller/tree/v6.16.0) · [Hooks](https://github.com/pyinstaller/pyinstaller-hooks-contrib) |
| PyModbus 3.11.4 e PySerial 3.5 | Licenças BSD individuais. O build inclui a licença da fonte oficial do PySerial mesmo quando o wheel omite o arquivo. [PyModbus](https://github.com/pymodbus-dev/pymodbus/tree/v3.11.4) · [PySerial](https://github.com/pyserial/pyserial/tree/v3.5) |
| FastAPI, Uvicorn, Starlette, h11, Pydantic e pydantic-core | Avisos e licenças dos wheels e de suas dependências diretas e transitivas aplicáveis ao Windows. [FastAPI](https://github.com/fastapi/fastapi) · [Uvicorn](https://github.com/Kludex/uvicorn) · [Starlette](https://github.com/Kludex/starlette) · [Pydantic](https://github.com/pydantic/pydantic) · [h11](https://github.com/python-hyper/h11) |
| cloudflared 2026.11.2, Go e módulos incorporados | Apache-2.0 no código do cloudflared. O build copia a licença do commit publicado, os avisos do Go 1.27.4 e os textos disponíveis dos módulos iniciais e substituídos. O inventário verifica os checksums dos módulos obtidos contra os metadados do binário. [Release oficial e SHA-256](https://github.com/cloudflare/cloudflared/releases/tag/2026.11.2) · [Código-fonte publicado](https://github.com/cloudflare/cloudflared/tree/dc57315806d5faa8715f728fd37b5302c81c467b) · [Go 1.27.4](https://github.com/golang/go/tree/go1.27.4) |
| Bibliotecas nativas, plugins Qt e runtimes do compilador | Identifique os binários no manifesto, incluindo DLLs redistribuíveis do runtime Microsoft quando presentes. Revise a origem e os termos de cada componente antes da publicação. [Redistribuição do Visual C++](https://learn.microsoft.com/cpp/windows/redistributing-visual-cpp-files) |

## Revisão antes da publicação pública

- Conciliar os módulos Python congelados, as DLLs, os plugins e os avisos nativos com os respectivos termos. Investigar registros com zero arquivos de licença e suprir os textos ou atribuições ausentes.
- Confirmar a opção de licença aplicável a cada módulo Qt. As DLLs ficam separadas. Verificar a possibilidade de substituição e depuração e providenciar a disponibilização do código-fonte correspondente e demais materiais exigidos para os componentes LGPL/GPL. Uma referência ao upstream ajuda na revisão e requer conferência de correspondência e disponibilidade.
- Conciliar o inventário Go com avisos específicos da release. O binário oficial do cloudflared informa revisão publicada e marca `+dirty`. Confirmar eventuais diferenças e materiais correspondentes caso as licenças incorporadas os exijam.
- Revisar os materiais completos na versão que será publicada e registrar o resultado no PR.

A coleta automatizada fornece evidências para a revisão. A conclusão jurídica e a autorização de redistribuição pública ficam sujeitas à revisão do mantenedor.
