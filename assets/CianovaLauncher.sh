#!/bin/bash
SELF_DIR="$(dirname "$(readlink -f "$0")")"
QT_DIR="${SELF_DIR}/_internal/PySide6/Qt"
WEBENGINE_DIR="${QT_DIR}/webengine"

export PATH="${SELF_DIR}/bin:$PATH"
export LD_LIBRARY_PATH="${WEBENGINE_DIR}/lib:${SELF_DIR}/_internal:${LD_LIBRARY_PATH}"
export MCPELAUNCHER_DATA_DIR="${SELF_DIR}/lib"
export QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --ignore-gpu-blocklist"
export QT_QUICK_BACKEND="software"

# QtWebEngine/QML empaquetados para mcpelauncher-webview (login Microsoft)
export QML_IMPORT_PATH="${WEBENGINE_DIR}/qml${QML_IMPORT_PATH:+:$QML_IMPORT_PATH}"
export QML2_IMPORT_PATH="${WEBENGINE_DIR}/qml${QML2_IMPORT_PATH:+:$QML2_IMPORT_PATH}"
export QT_PLUGIN_PATH="${QT_DIR}/plugins${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}"
export QTWEBENGINE_RESOURCES_PATH="${WEBENGINE_DIR}/resources"
export QTWEBENGINE_LOCALES_PATH="${WEBENGINE_DIR}/translations/qtwebengine_locales"
export QTWEBENGINEPROCESS_PATH="${WEBENGINE_DIR}/libexec/QtWebEngineProcess"

exec "${SELF_DIR}/CianovaLauncherMCPE" "$@"
