# -*- mode: python ; coding: utf-8 -*-
block_cipher = None

# ── Solo los módulos PySide6 que USAMOS ──
# Nada de collect_submodules/collect_dynamic_libs/collect_data_files
# porque traen todo Qt3D/QtWebEngine/QtQuick/QtQml/FFmpeg/QML tooling
NEEDED_PYSIDE_MODULES = [
    'PySide6',  # ← el package __init__.py
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PySide6.QtNetwork',
    'PySide6.QtUiTools',
    'PySide6.QtDBus',
    'PySide6.QtSvg',
    'PySide6.QtSvgWidgets',
    'PySide6.QtXml',
    'PySide6.QtPrintSupport',
    'PySide6.QtOpenGL',
    'PySide6.QtOpenGLWidgets',
]

# ── La única data que necesitamos de PySide6 (además de lo que los hooks
#    recolectan automáticamente) es el __init__.py del package.
#    Los Qt .so, plugins, y traducciones los colectan los hooks individuales.
import importlib.util
import os
_pyside6_spec = importlib.util.find_spec('PySide6')
_pyside6_dir = _pyside6_spec.submodule_search_locations[0] if _pyside6_spec else None
if _pyside6_dir is None:
    raise SystemExit("ERROR: PySide6 not found")
PYSIDE_INIT = [
    (_pyside6_dir + '/__init__.py', 'PySide6'),
]

# ── QtWebEngine para mcpelauncher-webview ──
# mcpelauncher-webview es un binario externo que carga Qt WebEngine desde
# QML (import QtWebEngine) y enlaza dinámicamente contra Qt6: necesita sus
# librerías, módulos QML, recursos, locales y QtWebEngineProcess. Se toman
# del wheel de PySide6 para que el portable sea autocontenido en login MS.
# Se copian después de COLLECT para que PyInstaller no arrastre todo Qt
# (Qt3D, Charts, etc.) al analizar estas librerías como dependencias.
import shutil

_ps_qt = os.path.join(_pyside6_dir, 'Qt')
_WEBENGINE_QT_LIBS = [
    'libQt6Positioning.so.6',
    'libQt6QmlDesignSupport.so.6',
    'libQt6QmlXmlListModel.so.6',
    'libQt6QuickControls2.so.6',
    'libQt6QuickControls2Basic.so.6',
    'libQt6QuickControls2BasicStyleImpl.so.6',
    'libQt6QuickControls2Fusion.so.6',
    'libQt6QuickControls2FusionStyleImpl.so.6',
    'libQt6QuickControls2Imagine.so.6',
    'libQt6QuickControls2ImagineStyleImpl.so.6',
    'libQt6QuickControls2Impl.so.6',
    'libQt6QuickControls2Material.so.6',
    'libQt6QuickControls2MaterialStyleImpl.so.6',
    'libQt6QuickControls2Native.so.6',
    'libQt6QuickControls2Universal.so.6',
    'libQt6QuickControls2UniversalStyleImpl.so.6',
    'libQt6QuickDialogs2.so.6',
    'libQt6QuickDialogs2QuickImpl.so.6',
    'libQt6QuickDialogs2Utils.so.6',
    'libQt6QuickLayouts.so.6',
    'libQt6QuickTemplates2.so.6',
    'libQt6QuickWidgets.so.6',
    'libQt6StateMachine.so.6',
    'libQt6StateMachineQml.so.6',
    'libQt6WebChannel.so.6',
    'libQt6WebChannelQuick.so.6',
    'libQt6WebEngineCore.so.6',
    'libQt6WebEngineQuick.so.6',
    'libQt6WebEngineQuickDelegatesQml.so.6',
    'libQt6WebEngineWidgets.so.6',
]
_WEBENGINE_QML_DIRS = [
    'QtWebEngine',
    'QtWebChannel',
    'QtQml',
    'QtQuick/Window',
    'QtQuick/Layouts',
    'QtQuick/Dialogs',
    'QtQuick/Templates',
    'QtQuick/Controls',
]
_WEBENGINE_QML_ROOT_FILES = [
    'QtQuick/qmldir',
    'QtQuick/plugins.qmltypes',
    'QtQuick/libqtquick2plugin.so',
]
_WEBENGINE_LOCALES = [
    'ca.pak', 'de.pak', 'en-GB.pak', 'en-US.pak', 'es-419.pak',
    'es.pak', 'fr.pak', 'it.pak', 'pt-BR.pak', 'pt-PT.pak',
]

# ── Pillow ──
from PyInstaller.utils.hooks import collect_submodules, collect_data_files, collect_dynamic_libs

pil_imports = collect_submodules('Pillow')
pil_data = collect_data_files('Pillow')
pil_bin = collect_dynamic_libs('Pillow')

# ── pypresence ──
pp_imports = collect_submodules('pypresence')
pp_data = collect_data_files('pypresence')
pp_bin = collect_dynamic_libs('pypresence')

# ── Datos del proyecto ──
my_datas = [
    ('assets', 'assets'),
    ('src/langs', 'src/langs'),
    ('Docs', 'Docs'),
]

datas = my_datas + PYSIDE_INIT + pil_data + pp_data
binaries = pil_bin + pp_bin
hiddenimports = (NEEDED_PYSIDE_MODULES
                 + ['PIL._tkinter_finder', 'pypresence']
                 + pil_imports + pp_imports)

a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'scipy', 'numpy', 'pandas', 'unittest',
              'pydoc', 'doctest', 'test', 'PySide6.Qt3D', 'PySide6.QtWebEngine',
              'PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets',
              'PySide6.QtQuick', 'PySide6.QtQml', 'PySide6.QtDesigner'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='CianovaLauncherMCPE',
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/media/icon.png'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=True,
    upx=False,
    upx_exclude=[],
    name='CianovaLauncherMCPE',
)

# ── Copiar runtime QtWebEngine al bundle (solo lo necesario) ──
_dist_root = os.path.join(DISTPATH, 'CianovaLauncherMCPE', '_internal')
_webengine_root = os.path.join(_dist_root, 'PySide6', 'Qt', 'webengine')
_webengine_lib = os.path.join(_webengine_root, 'lib')
os.makedirs(_webengine_lib, exist_ok=True)

for _lib_name in _WEBENGINE_QT_LIBS:
    _src = os.path.join(_ps_qt, 'lib', _lib_name)
    if os.path.isfile(_src):
        shutil.copy2(_src, os.path.join(_webengine_lib, _lib_name))

for _rel in _WEBENGINE_QML_DIRS:
    _src = os.path.join(_ps_qt, 'qml', _rel)
    _dst = os.path.join(_webengine_root, 'qml', _rel)
    if os.path.isdir(_src):
        shutil.copytree(
            _src, _dst, dirs_exist_ok=True,
            ignore=shutil.ignore_patterns('FluentWinUI3', 'designer'),
        )

for _rel in _WEBENGINE_QML_ROOT_FILES:
    _src = os.path.join(_ps_qt, 'qml', _rel)
    _dst = os.path.join(_webengine_root, 'qml', _rel)
    if os.path.isfile(_src):
        os.makedirs(os.path.dirname(_dst), exist_ok=True)
        shutil.copy2(_src, _dst)

_engine_resources = os.path.join(_ps_qt, 'resources')
if os.path.isdir(_engine_resources):
    shutil.copytree(
        _engine_resources,
        os.path.join(_webengine_root, 'resources'),
        dirs_exist_ok=True,
    )

_engine_locales = os.path.join(_ps_qt, 'translations', 'qtwebengine_locales')
_locales_dst = os.path.join(_webengine_root, 'translations', 'qtwebengine_locales')
os.makedirs(_locales_dst, exist_ok=True)
for _pak in _WEBENGINE_LOCALES:
    _src = os.path.join(_engine_locales, _pak)
    if os.path.isfile(_src):
        shutil.copy2(_src, os.path.join(_locales_dst, _pak))

_engine_process = os.path.join(_ps_qt, 'libexec', 'QtWebEngineProcess')
if os.path.isfile(_engine_process):
    _dst = os.path.join(_webengine_root, 'libexec', 'QtWebEngineProcess')
    os.makedirs(os.path.dirname(_dst), exist_ok=True)
    shutil.copy2(_engine_process, _dst)
    os.chmod(_dst, 0o755)
