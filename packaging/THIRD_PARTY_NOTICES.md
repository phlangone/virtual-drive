# Third-party notices

VirtualDrive source code is MIT-licensed. The distribution bundles third-party libraries under their own terms, not under the VirtualDrive MIT license.

- Python 3.11: PSF license; https://www.python.org/downloads/source/
- PyModbus 3.11.4: BSD-3-Clause; https://github.com/pymodbus-dev/pymodbus/tree/v3.11.4
- PySerial 3.5: BSD license; https://github.com/pyserial/pyserial/tree/v3.5
- Qt for Python / PySide6 and Shiboken6 6.8.3: open-source LGPLv3/GPL options, subject to each component's license. https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.8.3-src/ ; https://download.qt.io/official_releases/qt/6.8/6.8.3/single/
- PyInstaller 6.16.0: GPL with bootloader exception; https://github.com/pyinstaller/pyinstaller/tree/v6.16.0

The licenses directory contains the notices collected from installed distribution metadata, with an inventory. Qt libraries are dynamically linked and retained as separate files in the onedir bundle. Do not restrict users' rights to replace/debug LGPL libraries. Before public distribution, verify the exact bundled components, license texts, corresponding source availability and compliance obligations, including Qt LGPLv3 and Python runtime notices. This preliminary inventory is not a legal compliance certification.
