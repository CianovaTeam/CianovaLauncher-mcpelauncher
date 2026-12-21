"""Checks de empaquetado del runtime QtWebEngine para mcpelauncher-webview.

El login de Microsoft falla si mcpelauncher-webview (proceso externo al
launcher) no encuentra el modulo QML QtWebEngine y sus librerias:
- Portable/AppImage: lo aporta el wheel de PySide6 empaquetado.
- Flatpak: lo aporta io.qt.qtwebengine.BaseApp (no se duplica en el bundle).
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = ROOT / "CianovaLauncherMCPE.spec"
PORTABLE_SH = ROOT / "assets" / "CianovaLauncher.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
FLATPAK_MANIFEST = ROOT / "org.cianova.Launcher.yml"
CONSTANTS = ROOT / "src" / "constants.py"


def test_spec_bundles_qtwebengine_runtime_after_collect():
    spec = SPEC.read_text(encoding="utf-8")
    assert "libQt6WebEngineCore.so.6" in spec
    assert "libQt6WebEngineQuickDelegatesQml.so.6" in spec
    assert "QtWebEngineProcess" in spec
    assert "'QtWebEngine'" in spec
    # Se copia despues de COLLECT para no arrastrar todo Qt via PyInstaller.
    assert spec.index("coll = COLLECT(") < spec.index("_webengine_root =")


def test_portable_script_exports_webengine_paths():
    script = PORTABLE_SH.read_text(encoding="utf-8")
    for var in (
        "QML_IMPORT_PATH",
        "QML2_IMPORT_PATH",
        "QT_PLUGIN_PATH",
        "QTWEBENGINE_RESOURCES_PATH",
        "QTWEBENGINE_LOCALES_PATH",
        "QTWEBENGINEPROCESS_PATH",
    ):
        assert f"export {var}=" in script
    assert 'WEBENGINE_DIR="${QT_DIR}/webengine"' in script
    assert 'QML_IMPORT_PATH="${WEBENGINE_DIR}/qml' in script
    assert "WEBENGINE_DIR}/libexec/QtWebEngineProcess" in script
    assert "WEBENGINE_DIR}/lib" in script


def _workflow_text():
    return WORKFLOW.read_text(encoding="utf-8")


def test_appimage_installs_complete_qtwebengine_qml_deps():
    workflow = _workflow_text()
    for pkg in (
        "libqt6webenginequick6",
        "qml6-module-qtwebchannel",
        "qml6-module-qtwebengine ",
        "qml6-module-qtwebengine-controlsdelegates",
    ):
        assert pkg in workflow


def test_appimage_apprun_uses_bundled_webengine_runtime():
    workflow = _workflow_text()
    assert 'WEBENGINE_DIR="${QT_DIR}/webengine"' in workflow
    assert 'QML_IMPORT_PATH="${WEBENGINE_DIR}/qml:' in workflow
    assert 'QTWEBENGINEPROCESS_PATH="${WEBENGINE_DIR}/libexec/QtWebEngineProcess"' in workflow
    assert 'chmod +x "${APPDIR}/usr/lib/cianova/_internal/PySide6/Qt/webengine/libexec/QtWebEngineProcess"' in workflow
    assert 'LD_LIBRARY_PATH="${WEBENGINE_DIR}/lib:' in workflow


def test_flatpak_uses_baseapp_webengine_without_duplicating_bundle():
    manifest = FLATPAK_MANIFEST.read_text(encoding="utf-8")
    assert "base: io.qt.qtwebengine.BaseApp" in manifest
    assert "base-version: \"6.10\"" in manifest
    assert "QML_IMPORT_PATH=/app/lib/qml:/usr/lib/qml" in manifest
    assert "rm -rf /app/lib/cianova/_internal/PySide6/Qt/webengine" in manifest


def test_dependency_map_reports_webengine_qml_packages():
    constants = CONSTANTS.read_text(encoding="utf-8")
    for pkg in (
        "libqt6webenginequick6",
        "qml6-module-qtwebchannel",
        "qml6-module-qtwebengine",
        "qml6-module-qtwebengine-controlsdelegates",
    ):
        assert pkg in constants
    # La lista APT debe quedar en el bloque APT.
    apt_block = re.search(r'"APT":\s*\[(.*?)\]', constants, re.DOTALL).group(1)
    assert "qml6-module-qtwebengine" in apt_block
