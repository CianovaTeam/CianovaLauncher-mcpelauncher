# 📖 USAGE.md — CianovaLauncher

> Guía de uso para **desarrolladores y agentes IA**.  
> Manual de usuario final: [MANUAL DE USO.md](MANUAL%20DE%20USO.md)

---

## 1. Setup del entorno de desarrollo

### Requisitos
- Python **3.10+** (`python3 --version`)
- pip
- git
- (Recomendado) Linux con display disponible para testing visual

### Instalación rápida

```bash
# Clonar el repositorio
git clone https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher.git
cd CianovaLauncher-mcpelauncher

# Crear y activar entorno virtual
python3 -m venv venv
source venv/bin/activate

# Instalar dependencias Python
pip install -r requirements.txt
# Instala: PySide6, Pillow, pypresence
```

### Ejecutar en desarrollo

```bash
# Opción A (recomendada): script oficial de dev — crea logs en logs/, activa venv, LD_LIBRARY_PATH de bin/lib:
./run.sh

# Opción B (forma estándar, desde la raíz del proyecto, venv activo):
python -m src.main

# NOTA: El módulo se corre con -m para que los imports relativos funcionen.
# NO ejecutar: python src/main.py  (falla con ImportError en imports relativos)
```

> `run.sh` exporta `CIANOVA_DEBUG=1`, pero **esa variable ya no se usa en el código** (candidato de limpieza; ver `Docs/HANDOFF.md`). Los logs ahora van al `logs/` local vía `logger.init()`, no por este env-var.

---

## 2. Argumentos de línea de comando

```bash
python -m src.main [OPCIONES]
```

| Argumento | Efecto |
|-----------|--------|
| `--test-mode` | Abre `TestWindow` (pruebas de componentes UI sin config real) |
| `--first-wizard` | Fuerza el `SetupWizard` aunque los términos ya hayan sido aceptados |
| `--factory-reset` | Abre diálogo de confirmación para borrar toda la configuración |
| `--force-flatpak-ui` | Simula entorno Flatpak (activa código específico de Flatpak sin estarlo) |
| `--force-nvidia-ui` | Simula detección de GPU Nvidia |
| `--version <nombre>` | Lanza directamente la versión especificada (si está instalada). El parsing ocurre en `main_window.py` (busca `--version` en `sys.argv`), no en `main.py` |

---

## 3. Builds de distribución

### 3.1 Build portable (PyInstaller)

```bash
./build.sh
```

Qué hace internamente:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt pyinstaller
./venv/bin/pyinstaller --noconfirm --clean CianovaLauncherMCPE.spec
```

**Output:** `dist/CianovaLauncherMCPE/` — directorio autocontenido

El `.spec` define qué assets empaquetar (`icon.png`, `steve.png`, `assets/`, `src/langs/`, `libs_mc/`, etc.) y excluye módulos innecesarios.

### 3.2 Build Flatpak

> **Prerequisito:** El build portable debe existir en `dist/CianovaLauncherMCPE/`.

```bash
./build-flatpak.sh
```

Pasos del script:
1. Verifica que `flatpak` y `flatpak-builder` están instalados
2. Añade Flathub si no está configurado
3. Instala runtimes: `org.kde.Platform//6.10`, `org.kde.Sdk//6.10`, `io.qt.qtwebengine.BaseApp//6.10`
4. Copia el bundle a `launcher-build/`
5. `flatpak-builder --user --install --force-clean build-dir org.cianova.Launcher.yml`

**Ejecutar el Flatpak instalado:**
```bash
flatpak run org.cianova.Launcher
```

**Crear bundle distribuible:**
```bash
flatpak build-bundle ~/.local/share/flatpak/repo CianovaLauncher.flatpak org.cianova.Launcher
```

**Crear repositorio Flatpak:**
```bash
# El workflow de release lo publica en CianovaTeam/flatpak-app (repo_dist)
# Para testing local:
flatpak build-update-repo --gpg-sign=KEY_ID ~/.local/share/flatpak/repo
```

---

## 4. Tests

```bash
# Suite completa sin display (como en CI):
QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q

# Un módulo específico:
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_config_manager.py -v

# Con cobertura:
pip install pytest-cov
QT_QPA_PLATFORM=offscreen python -m pytest tests/ --cov=src --cov-report=term-missing
```

### Fixtures disponibles (`tests/conftest.py`)

```python
# Sesión: logger inicializado en directorio temporal
@pytest.fixture(scope="session", autouse=True)
def init_logger(): ...

# Por test: ConfigManager sobre archivo JSON temporal
@pytest.fixture
def tmp_config():
    # retorna (cm: ConfigManager, config_path: str)
    yield cm, tmp.name
    os.unlink(tmp.name)  # cleanup automático
```

### Catálogo de tests

> **39 módulos de test** + `conftest.py` + `__init__.py` (41 archivos `.py` en `tests/`).

| Área | Archivos |
|------|----------|
| Configuración, perfiles y versiones | `test_config_manager.py`, `test_profiles.py`, `test_version_ops.py`, `test_versions.py`, `test_build_info.py` |
| Hardware, entorno y procesos | `test_hardware.py`, `test_process_utils.py`, `test_launch_env.py`, `test_colors.py`, `test_language_manager.py` |
| Logs y sistema | `test_logger.py`, `test_game_log_limiter.py`, `test_syntax.py` |
| Addons, mods y packs | `test_addon_export.py`, `test_card_icon_restore.py`, `test_packs_tab.py`, `test_moddb_service.py`, `test_drm_mod.py`, `test_drm_update.py` |
| Noticias, actualizaciones e integraciones | `test_news_service.py`, `test_update_checker.py`, `test_discord_rpc.py`, `test_self_update.py` |
| Empaquetado y release | `test_packaging_webengine.py`, `test_release_workflow.py` |
| Interfaz y diálogos | `test_logs_tab.py`, `test_main_window_tabs.py`, `test_news_carousel.py`, `test_play_edit_mode.py`, `test_play_right_panel.py`, `test_play_sidebar.py`, `test_play_sticker_watermark.py`, `test_screenshots_scan.py`, `test_settings_launch_layout.py`, `test_settings_news.py`, `test_custom_dialogs.py`, `test_dialogs_ui.py`, `test_pixel_badge.py`, `test_setup_wizard.py` |

Los tests de GUI usan `QT_QPA_PLATFORM=offscreen` por lo que no necesitan display. Los tests de lógica usan mocks y no requieren red.

---

## 5. Directorios de datos en runtime

```
~/.local/share/mcpelauncher/           ← app.active_path (modo local)
├── cianovalauncher-config.json         ← configuración del launcher
├── versions/                           ← versiones de Minecraft
│   └── 1.21.0.3/
│       ├── .install_source             ← JSON: {"source": "google_play", "installed_at": "..."}
│       └── [assets del juego]
├── profiles/                           ← perfiles de usuario
│   └── Default/
│       └── games/
│           └── com.mojang/
│               ├── minecraftWorlds/
│               ├── Screenshots/
│               └── minecraftpe/
│                   └── options.txt
├── games → profiles/Default/games      ← symlink activo al perfil actual
├── mods/                               ← mods instalados
│   ├── mods_config.json                ← {"zoom": true, "fullbright": false}
│   ├── moddb_cache.json                ← caché del ModDB
│   └── mcpelauncher-updates/           ← mod DRM
│       └── v1.0.0/
│           └── x86_64/
│               └── libmcpelauncher-updates.so
├── logs/
│   └── CianovaLauncher_20261010120000_1.log
├── bin/                                ← scripts helper (credential helper)
│   └── mcpelauncher-ui-qt              ← generado por _ensure_credential_helper
├── lib/
│   └── x86_64/
│       ├── libsqliteX.so               ← copiado por _ensure_mc_libraries
│       └── libmcpelauncher_mod.so
└── mcpelauncher-updates-oss.pass       ← DRM bypass token

# En Flatpak:
~/.var/app/org.cianova.Launcher/data/mcpelauncher/
```

---

## 6. Variables de entorno del juego

El launcher construye las env-vars en `launch_game()` antes de `subprocess.Popen`. Dependiendo de la configuración activa:

| Variable de entorno | Activada por | Efecto |
|---------------------|-------------|--------|
| `__NV_PRIME_RENDER_OFFLOAD=1` | NVIDIA Prime | Offload rendering a GPU NVIDIA |
| `__GL_VENDOR_LIBRARY_NAME=nvidia` | NVIDIA Prime | Selecciona driver NVIDIA |
| `__VK_LAYER_NV_optimus=NVIDIA_only` | NVIDIA Prime | Vulkan sólo con NVIDIA |
| `DRI_PRIME=1` | NVIDIA Prime + Force Discrete GPU | Usa GPU discreta |
| `__GL_THREADED_OPTIMIZATIONS=1` | NVIDIA Prime | Optimizaciones de threading GL |
| `__GL_GSYNC_ALLOWED=1` | NVIDIA Prime | Permite G-Sync |
| `__GL_VRR_ALLOWED=1` | NVIDIA Prime | Permite Variable Refresh Rate |
| `MESA_LOADER_DRIVER_OVERRIDE=zink` | Zink Mode | OpenGL sobre Vulkan |
| `MESA_LOADER_DRIVER_OVERRIDE=...` | Force OpenGL | Override de driver Mesa |
| `MESA_GLES_VERSION_OVERRIDE=3.2` | Force GLES 3.2 | Override de versión OpenGL ES |
| `MESA_NO_ERROR=1` | Disable VSync | Desactiva VSync, mejora FPS |
| `DRI_PRIME=1` | Force Discrete GPU | Usa GPU discreta (alternativa) |
| `LD_PRELOAD=libgamemodeauto.so` | Gamemode | Activa Feral Gamemode |
| Definidas por usuario | Custom ENV | Cualquier variable arbitraria |

**Inyección en Flatpak:** Si el cmd incluye `flatpak run`, las vars se añaden como `--env=K=V`. Si es `flatpak-spawn --host`, se añade `env K=V` entre `--host` y el comando real.

---

## 7. Añadir funcionalidad nueva — Guía práctica

### Nueva opción de configuración

```python
# 1. src/core/config_keys.py
CONFIG_KEY_MI_OPCION = "mi_opcion"

# 2. src/core/config_manager.py — default_config dict
c.CONFIG_KEY_MI_OPCION: False,

# 3. Leer en cualquier código
valor = app.config_manager.get(c.CONFIG_KEY_MI_OPCION, False)

# 4. Escribir (thread-safe, con debounce)
app.config_manager.set(c.CONFIG_KEY_MI_OPCION, True)
```

### Nueva cadena de UI

```python
# 1. src/langs/en.json (y los otros 6 idiomas)
{"UI_MI_CADENA": "My text with {variable}"}

# 2. src/core/ui_strings.py (fallback)
UI_MI_CADENA = "My text with {variable}"

# 3. Uso en código
label.setText(c.t("UI_MI_CADENA", variable="valor"))
```

### Nuevo tab en la ventana principal

```python
# 1. Crear src/gui/tabs/mi_tab.py
from PySide6.QtWidgets import QWidget, QVBoxLayout
from src import constants as c

class MiTab(QWidget):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        # ... construir UI

# 2. src/gui/main_window.py — en CianovaLauncherApp.__init__
from src.gui.tabs.mi_tab import MiTab
self.mi_tab = MiTab(self.tab_widget, self)
self.mi_tab.setObjectName("MiTab")
self.tab_widget.addTab(self.mi_tab, c.t("UI_TAB_MI_TAB"))
```

### Nuevo icono vectorial

```python
# src/utils/voxel_icons.py
def make_mi_icono(hex_color: str, size: int = 24) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(hex_color)
    # ... dibujar con QPainter primitives
    p.end()
    return QIcon(pm)
```

### Nueva operación asíncrona (background task)

```python
from src.core.worker import LogicWorker

def mi_tarea_lenta(arg1, arg2):
    # NO usar Qt desde aquí
    return resultado

worker = LogicWorker(mi_tarea_lenta, arg1, arg2)
worker.finished.connect(lambda res: label.setText(str(res)))
worker.error.connect(lambda err: messagebox.showerror(app, "Error", err))
worker.start()
app._mi_worker_ref = worker  # mantener referencia para evitar GC
```

### Selección nativa de archivos (zenity)

```python
from src.utils.dialogs import ask_open_filename_native, ask_directory_native

apk_path = ask_open_filename_native(
    c.t("UI_OPEN_FILE_TITLE"),          # título ya traducido
    "APK (*.apk);;Archivos (*)",        # filtro de formatos
)
# Intenta zenity (theming nativo del host, útil en Flatpak). Si no existe,
# cae a QFileDialog nativo. Retorna str | None (None = cancelado).
```

---

## 8. Debug y troubleshooting

```bash
# Ver logs en tiempo real (modo local):
tail -f ~/.local/share/mcpelauncher/logs/CianovaLauncher_*.log

# Ver logs Flatpak:
tail -f ~/.var/app/org.cianova.Launcher/data/mcpelauncher/logs/CianovaLauncher_*.log

# Lanzar en modo test (componentes UI sin config):
python -m src.main --test-mode

# Forzar el asistente de configuración:
python -m src.main --first-wizard

# Reset completo de configuración:
python -m src.main --factory-reset

# Ver qué versión se intentaría lanzar:
python -m src.main --version "1.21.0.3"

# Simular entorno Flatpak sin serlo:
python -m src.main --force-flatpak-ui
```

### Problemas comunes de desarrollo

| Síntoma | Causa probable | Solución |
|---------|---------------|----------|
| `ImportError: cannot import name X from src` | Ejecutado como `python src/main.py` | Usar `python -m src.main` |
| `!UI_MI_CLAVE!` en la UI | Clave no existe en JSON de idioma | Añadir a todos los `langs/*.json` |
| Config no persiste | Usando `app.config[k] = v` directamente | Usar `app.config_manager.set(k, v)` |
| UI se congela en operación lenta | Código bloqueante en hilo principal | Mover a `LogicWorker` o `QThread` |
| `ModuleNotFoundError` en tests | Test importa módulo de GUI que necesita display | Mockear con `pytest-mock` o `unittest.mock` |

---

*CianovaLauncher — Guía de uso y desarrollo. Última revisión: 2026-12-27.*
