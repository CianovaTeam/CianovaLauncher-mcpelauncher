# 🤖 AGENTS.md — CianovaLauncher

> **Guía de onboarding para agentes IA.** Leer completo antes de tocar cualquier archivo.  
> Documentación extendida en [`Docs/`](Docs/) — empieza por [`Docs/ARCHITECTURE.md`](Docs/ARCHITECTURE.md).

---

## ¿Qué es este proyecto?

**CianovaLauncher v3.2** es una interfaz gráfica (Python 3.10 + PySide6/Qt6) para gestionar
e iniciar **Minecraft: Bedrock Edition en Linux** usando el motor open-source
[mcpelauncher-manifest](https://github.com/minecraft-linux/mcpelauncher-manifest).

El launcher **no incluye el juego**. Su función es:
1. Gestionar versiones extraídas de APK o descargadas desde Google Play.
2. Orquestar el binario `mcpelauncher-client` con las flags, env-vars y mods correctos.
3. Proveer una UX completa: perfiles, mods, mundos, capturas, configuración avanzada.

| Dato | Valor |
|------|-------|
| Versión estable | **3.2** ("UI Update") — `VERSION_LAUNCHER` se estampa desde el tag `vX.Y.Z` (`src/build_info.py`) |
| Versión en desarrollo | **4.0.0** (Changelog `[Sin publicar]`) — rama `feature/logs-tab` |
| Rama activa | `feature/logs-tab` (Logs renovada, noticias, paneles colapsables y rendimiento). Estable: `mainqt6` |
| Python mínimo | 3.10 |
| UI framework | PySide6 (Qt6) |
| Distribución | Flatpak `org.cianova.Launcher` + portable `.tar.gz` + AppImage |
| Tests | pytest (`tests/` — 39 módulos de test + `conftest.py`) |
| Idiomas | 7 (en, es, fr, it, pt, ca, de) |
| Plataforma | **Linux únicamente** |
| Licencia | GPL v3 |
| Web | [cianovalauncher.org](https://cianovalauncher.org) |

---

## Mapa del repositorio (nivel raíz)

```
CianovaLauncher-mcpelauncher/
│
├── src/                       ← Código fuente Python
│   ├── main.py                ← Entry point: scaling pre-init, QApp, setup wizard
│   ├── constants.py           ← Namespace único de constantes (re-exporta sub-módulos)
│   ├── core/                  ← Lógica de negocio (no crea widgets Qt propios)
│   ├── gui/                   ← Widgets, diálogos y tabs de la interfaz
│   ├── utils/                 ← Utilidades sin estado: logger, colores, imágenes
│   └── langs/                 ← JSONs de traducción (en, es, fr, it, pt, ca, de)
│
├── tests/                     ← Tests pytest (cobertura: capa core + utils)
├── Docs/                      ← Documentación técnica completa
│   ├── AGENTS.md              ← Esta guía extendida (contexto adicional)
│   ├── ARCHITECTURE.md        ← Capas, flujos, modos, decisiones de diseño
│   ├── USAGE.md               ← Setup dev, builds, tests, CLI args, debug
│   ├── API_REFERENCE.md       ← Firmas de todas las funciones/clases públicas
│   └── CONTRIBUTING.md        ← Convenciones de código, workflow PR, checklist
│
├── assets/                    ← Imágenes, iconos (icon.png, steve.png, creeper_forward.png)
├── flatlibs/                  ← Fuentes para el build Flatpak (libevdev, libzip, protobuf)
├── libs_mc/                   ← Librerías nativas de Minecraft (libsqliteX.so, gamecontrollerdb.txt)
├── bin/                       ← Binarios mcpelauncher pre-compilados (mcpelauncher-client, etc.)
│
├── org.cianova.Launcher.yml   ← Manifiesto Flatpak (runtime KDE 6.10 + qtwebengine)
├── CianovaLauncherMCPE.spec   ← Spec PyInstaller para build portable
├── build.sh                   ← Build portable: venv → pip → pyinstaller
├── build-flatpak.sh           ← Build Flatpak: verifica deps, instala runtimes, flatpak-builder
├── .github/workflows/
│   ├── ci.yml                 ← CI: pytest (3.12/3.13) + compileall + ruff crítico + actionlint
│   ├── codeql.yml             ← CodeQL security-extended (push/PR a mainqt6 + semanal)
│   ├── nightly.yml            ← Build PyInstaller diario (smoke de empaquetado, artefacto 7d)
│   └── release.yml            ← Release: validate → PyInstaller → Flatpak → AppImage → Release → flatpak-app
└── requirements.txt           ← PySide6, Pillow, pypresence
```

---

## Mapa de `src/core/` (lógica de negocio)

| Módulo | Responsabilidad clave |
|--------|-----------------------|
| `app_logic.py` | **Fachada pública** — re-exporta todo; `launch_game`, `kill_game`, DRM, mods, shaders |
| `config_manager.py` | R/W JSON con `threading.RLock` + debounce 400ms; `ConfigManager.get/set` |
| `config_keys.py` | **Sólo constantes** de clave — hoja del grafo de imports, sin dependencias |
| `values.py` | **Sólo constantes** de modo/estilo — hoja del grafo de imports |
| `version_ops.py` | `get_installed_versions`, `resolve_version` (4 estrategias), `process_apk`, shortcuts |
| `install_ops.py` | `SleekVersionCard` (drag & drop D&D), `detect_installation`, delegates a otros módulos |
| `google_integration.py` | Sesión Google Play, `download_and_install_google`, `QProcess`-based download |
| `addon_manager.py` | Scan de mods `.so`, launch-state por mod, instalar/habilitar/deshabilitar |
| `moddb_service.py` | Fetch + caché local de `moddb.json`; workers Qt `ModDBFetchWorker`, `ModInstallWorker`, `DRMInstallWorker` |
| `profiles.py` | Sistema de perfiles con **symlinks** (`games/ → profiles/{name}/games/`) |
| `hardware.py` | CPU flags (`/proc/cpuinfo`), OpenGL ES version (`glxinfo`), rango de compatibilidad |
| `discord_rpc.py` | `DiscordRPC` — thread separado, `pypresence`, idle/playing states |
| `update_checker.py` | `UpdateChecker(QNetworkAccessManager)` — async, soporta `hotfix` con `id`/`force` |
| `news_service.py` | Feed de noticias (`cianova-news`): índice, filtros, caché de docs/imágenes (Qt-free) |
| `news_workers.py` | `NewsIndexWorker`, `NewsDocWorker`, `NewsImageWorker` — red de noticias fuera del hilo UI |
| `language_manager.py` | Carga JSON, registra `c.t = lambda key, **kw: _translate(...)` |
| `ui_utils.py` | `FlowLayout` (wrap responsive), `ResponsiveGridLayout`, `CreeperWatermarkWidget`, `clear_layout` |
| `ui_strings.py` | Fallback de strings como constantes Python (cuando no hay JSON cargado) |
| `dependencies.py` | Abre `DependenciesDialog`; `show_dep_results` es alias retrocompat |
| `worker.py` | `LogicWorker(QThread)` — base genérica: `task(*args)` → `finished` / `error` signals |

## Mapa de `src/gui/` (interfaz de usuario)

| Módulo | Responsabilidad clave |
|--------|-----------------------|
| `main_window.py` | `CianovaLauncherApp(QMainWindow)` — init, tabs, theming, tray, game monitor |
| `nav_widgets.py` | `AnimatedTabBar` (sliding indicator, modo compacto, profile pill), `AnimatedTabWidget` (cross-fade + slide), `HamburgerNavMenu` y `VisualLabel` |
| `setup_wizard.py` | 7 pasos (`total_steps = 7`): idioma → términos legales → migración → estilo → instalación → changelog → resumen |
| `install_dialog.py` | Instalación APK / URL / Google Play con `QProcess` y barra de progreso; widgets en `install_login_widgets.py`, `install_version_widgets.py` y `install_apk_widgets.py` |
| `migration_wizard.py` | Migración de datos entre modos de instalación |
| `game_config_dialog.py` | Configuración avanzada: `options.txt`, env-vars, shaders |
| `addon_manager_dialog.py` | Explorador/gestor de mods con preview e instalación desde ModDB |
| `version_manager_dialog.py` | Vista de versiones con rename, shortcut, backup |
| `profile_manager_dialog.py` | CRUD de perfiles de usuario |
| `compatible_versions_dialog.py` | Tabla de versiones MC y requisitos de hardware |
| `dependencies_dialog.py` | Verificador de paquetes del sistema por PKG manager |
| `changelog_dialog.py` | Visor Markdown del changelog |
| `news_feed_dialog.py` | Feed de noticias: lista + detalle Markdown, workers de doc/imagen |
| `custom_dialogs.py` | `showinfo/showerror/showwarning/askyesno` — reemplazo QSS-styled de `QMessageBox` |
| `progress_dialog.py` | Diálogo de progreso simple para workers |
| `skin_pack_tool.py` | Herramienta de importación/exportación de skin packs |
| `test_window.py` | Ventana de pruebas de componentes (`--test-mode`) |
| `tabs/play_tab.py` | Selector de versiones (lista/grid), botón Play, FlowLayout de indicadores/pills, paneles colapsables y marca de agua; submódulos `play_cards.py` y `play_sidebar_widgets.py` |
| `tabs/settings_tab.py` | Configuración completa (~140 KB); controles y tarjetas en `settings_controls.py` y `settings_cards.py` |
| `tabs/mods_tab.py` | Explorador de mods con toggle launch-state y actions ModDB |
| `tabs/packs_tab.py` | Resource packs y behavior packs |
| `tabs/worlds_tab.py` | Mundos de `games/com.mojang/minecraftWorlds/` |
| `tabs/screenshots_tab.py` | Visor de capturas con preview |
| `tabs/tools_tab.py` | Tarjetas con iconos vectoriales, badges de estado (DRM, shaders, compatibilidad) |
| `tabs/logs_tab.py` | Lectura incremental de logs; indicador de sesión activa vs. historial |
| `tabs/about_tab.py` | Créditos, versión, links del proyecto |

> **Nota sobre tabs:** `main_window.py` registra exactamente **5 tabs** en el `AnimatedTabWidget`: Play, Tools, Settings, About y Logs. Los demás archivos de `gui/tabs/` (`mods_tab.py`, `packs_tab.py`, `worlds_tab.py`, `screenshots_tab.py`) son **subvistas/widgets** instanciados dentro de Play o Tools, no tabs independientes del tab widget.

---

## Mapa de `src/utils/` (utilidades compartidas)

| Módulo | Responsabilidad clave |
|--------|-----------------------|
| `logger.py` | `Logger` Singleton con `RotatingFileHandler` (5 MB × 30 archivos); `logger.init()` una sola vez en `main.py` |
| `colors.py` | `blend_colors`, `desaturate_color`, `adjust_color`, `hex_to_rgba` — generación de paletas QSS |
| `image_manager.py` | `ImageManager` con caché LRU (50 entradas); PNG/SVG, fallback `/app/bin/` en Flatpak; `get_tinted_icon` |
| `process_utils.py` | `is_running_in_flatpak()`, `host_prefix()`, `host_command()`, `open_path()` — abstracción sandbox |
| `resource_path.py` | `resource_path()` — resuelve rutas en dev vs. `sys._MEIPASS` (PyInstaller) con fallback multi-tier |
| `safe_archive.py` | `safe_extractall`, `UnsafeArchiveError` — protección Zip Slip / path traversal |
| `voxel_icons.py` | Iconos vectoriales dibujados con `QPainter` al color de acento del tema activo |
| `dialogs.py` | Selectores nativos de archivo/carpeta: zenity con fallback a `QFileDialog` (`ask_open_filename_native`, `ask_save_filename_native`, `ask_directory_native`, `ask_open_filenames_native`); usado por tabs y diálogos de versiones/migración/skins |
| `remote_json.py` | `fetch_remote_json_with_cache` — fetch con reintentos, espejos (jsDelivr) y caché local; usado por manifiestos, warnings e índice de noticias |

---

## 🔴 Reglas críticas — Leer antes de editar

### R1 — Namespace único de constantes
```python
# ✅ Siempre importar así:
from src import constants as c
label.setText(c.t("UI_MI_CLAVE"))
timeout = c.UPDATE_CHECK_INTERVAL

# ❌ Nunca hardcodear strings o duplicar constantes en módulos individuales
label.setText("Mi texto")
```
`constants.py` re-exporta `values.py`, `config_keys.py` y `ui_strings.py` al final del archivo.

### R2 — Grafo de imports: orden estricto anti-circular
```
values.py ──────────────────────────────────────────┐
config_keys.py ──────────────────────────────────── ▼
ui_strings.py ──────────────────────────────── constants.py ← todo lo demás
```
`values.py` y `config_keys.py` **NO pueden importar nada del proyecto**.

### R3 — Thread safety en config
```python
# ✅ Thread-safe: debounce + RLock internos
app.config_manager.set(c.CONFIG_KEY_LANGUAGE, "es")
valor = app.config_manager.get(c.CONFIG_KEY_LANGUAGE, "en")

# ❌ No escribir directamente al dict desde threads secundarios
app.config["language"] = "es"  # Sin debounce, sin lock
```

### R4 — Updates de UI sólo desde el hilo principal
```python
# ✅ Desde threads secundarios, usar QTimer o signals Qt:
QTimer.singleShot(0, lambda: label.setText("listo"))

# O signals Qt:
class Worker(QThread):
    result = Signal(str)
    def run(self): self.result.emit("valor")
worker.result.connect(label.setText)
```

### R5 — Flatpak awareness obligatorio
```python
from src.utils.process_utils import is_running_in_flatpak, host_prefix

# Rutas:
if is_running_in_flatpak():
    data_path = os.path.join(home, c.FLATPAK_DATA_DIR, app_id, "data", "mcpelauncher")
else:
    data_path = os.path.join(home, c.LOCAL_SHARE_DIR)

# Comandos en el host (desde sandbox):
prefix = host_prefix()  # ["flatpak-spawn", "--host"] o None
cmd = (prefix + ["mcpelauncher-client", ...]) if prefix else ["mcpelauncher-client", ...]
```

### R6 — Logger, nunca `print()`
```python
from src.utils.logger import logger
logger.info("Versión instalada: %s", version)
logger.error("Fallo en APK: %s", e)
# logger es un Singleton; llamar logger.init() sólo una vez en main.py
```

### R7 — Traducciones en los 7 idiomas
Al añadir cualquier string visible al usuario:
1. Añadir clave en los **7 archivos** `src/langs/{en,es,fr,it,pt,ca,de}.json`
2. Opcionalmente añadir fallback en `src/core/ui_strings.py`
3. Usar siempre `c.t("UI_MI_CLAVE", **kwargs)` en el código

### R8 — Seguridad en archivos: usar `safe_archive`
```python
from src.utils.safe_archive import safe_extractall, UnsafeArchiveError
# Protege contra Zip Slip / path traversal
safe_extractall(zip_ref, dest_dir)
```

---

## Flujo de arranque de la aplicación

```
main.py
 │
 ├─ 1. Lee ui_scale del JSON ANTES de crear QApplication (requisito Qt)
 ├─ 2. QApplication()
 ├─ 3. logger.init()
 ├─ 4. CianovaLauncherApp(launcher_path, force_flatpak_ui, force_nvidia_ui)
 │      ├─ ConfigManager(config_path) → merge defaults → carga config
 │      ├─ language_manager.load_language(lang) → registra c.t()
 │      ├─ detect_installation(app) → establece app.active_path
 │      ├─ [Flatpak] setup_flatpak_environment, check_migration_needed
 │      ├─ DiscordRPC — lazy start si está habilitado
 │      ├─ AnimatedTabWidget + 5 tabs (Play, Tools, Settings, About, Logs)
 │      ├─ QSystemTrayIcon setup
 │      └─ apply_theme_settings() → QSS global basado en tema + color de acento
 │
 ├─ 5. [--test-mode] → abre TestWindow() y sale (no crea CianovaLauncherApp)
 ├─ 6. [--factory-reset] → askyesno de confirmación → borra config y sale
 ├─ 7. [Primera ejecución] → detect_installation + migración de install mode
 ├─ 8. [Términos no aceptados o --first-wizard] → SetupWizard.exec() (7 pasos)
 │      └─ Si rechazado → sys.exit(0) · Si aceptado → QTimer(2s) → check_drm_alert
 └─ 9. [Términos ya aceptados]
        ├─ QTimer(1s) → check_version_update
        ├─ QTimer(3s) → check_drm_alert
        └─ window.show() → app.exec()
```

---

## Flujo de lanzamiento del juego (`launch_game`)

```
play_tab.get() → version_name
 │
 ├─ Construir cmd según MODE_BIN_*:
 │   ├─ system  → ["mcpelauncher-client", "-dg", vpath]
 │   ├─ custom  → [binary_path, "-dg", vpath]
 │   └─ flatpak → ["flatpak", "run", fid, "-dg", vpath]
 │                 (o host_prefix si estamos en Flatpak sandbox)
 │
 ├─ [gamemode] → prefija "gamemoderun" al cmd
 │
 ├─ Verificar DRM:
 │   ├─ install_source == "google_play":
 │   │   ├─ drm "missing" → preguntar instalar → bloquear lanzamiento
 │   │   └─ drm "disabled" → advertir → bloquear lanzamiento
 │   └─ install_source != "google_play":
 │       └─ excluir DRM mod de la lista de mods a cargar
 │
 ├─ Añadir mods: cmd.extend(["-m", mod_dir]) por cada mod habilitado
 │
 ├─ Pre-launch helpers:
 │   ├─ _ensure_mc_libraries → copia libsqliteX.so si falta
 │   ├─ _ensure_drm_token → crea mcpelauncher-updates-oss.pass
 │   └─ _ensure_credential_helper → crea script mcpelauncher-ui-qt
 │
 ├─ Construir env:
 │   ├─ [Flatpak] limpia LD_LIBRARY_PATH (conflicto Qt6 bundle vs. runtime)
 │   ├─ [Flatpak] prepend active_path/bin/ a PATH (credential helper)
 │   ├─ [custom] prepend mc_libs_path a PATH
 │   ├─ [nvidia_prime] → __NV_PRIME_RENDER_OFFLOAD, __GL_VENDOR_LIBRARY_NAME, etc.
 │   ├─ [zink_mode] → MESA_LOADER_DRIVER_OVERRIDE=zink
 │   ├─ [force_opengl] → MESA_LOADER_DRIVER_OVERRIDE=<driver>
 │   ├─ [force_gles32] → MESA_GLES_VERSION_OVERRIDE=3.2
 │   ├─ [disable_vsync] → MESA_NO_ERROR=1
 │   ├─ [force_discrete_gpu] → DRI_PRIME=1
 │   └─ [custom_env] → parsea con shlex.split()
 │
 ├─ inyectar env-vars en cmd (--env= si flatpak run, env en flatpak-spawn)
 │
 ├─ subprocess.Popen(cmd, env, cwd=active_path, stdout/stderr → log file)
 │   └─ Fallback: os.execve si Popen falla (PermissionError/OSError)
 │
 ├─ discord_rpc.set_playing(version)
 │
 └─ launch_action:
     ├─ "close" → app.close()
     ├─ "hide"  → app.hide_to_tray()
     └─ "none"  → mantener ventana visible
```

---

## Atributos clave del objeto `app` (CianovaLauncherApp)

Todos los módulos de `core/` reciben `app` como primer argumento. Estos son los atributos que pueden leer/escribir:

| Atributo | Tipo | Descripción |
|----------|------|-------------|
| `app.active_path` | `str \| None` | Ruta base de datos MC (`~/.local/share/mcpelauncher/`) |
| `app.config` | `dict` | Dict de config activo (referencia al mismo objeto de ConfigManager) |
| `app.config_manager` | `ConfigManager` | Usar para `get/set` con persistencia |
| `app.home` | `str` | `os.path.expanduser("~")` |
| `app.running_in_flatpak` | `bool` | True si sandbox Flatpak activo |
| `app.our_data_path` | `str` | Datos propios del Flatpak |
| `app.flatpak_path` | `str` | Datos del Flatpak de mcpelauncher (si instalado) |
| `app.compiled_path` | `str` | Ruta de datos en modo local |
| `app.is_flatpak` | `bool` | True si install mode usa Flatpak de mcpelauncher |
| `app.profiles_supported` | `bool` | False si el sistema no soporta symlinks |
| `app.our_flatpak_id` | `str \| None` | App ID del Flatpak de CianovaLauncher |
| `app.play_tab` | `PlayTab` | Referencia al tab de Play |
| `app.logic` | `module(app_logic)` | Módulo de lógica (fachada) |
| `app._game_process` | `subprocess.Popen \| None` | Proceso del juego en ejecución |
| `app._discord_rpc` | `DiscordRPC` | Instancia de Discord RPC |
| `app.current_accent_color` | `str` | Color hex del tema activo |
| `app.is_dark_mode` | `bool` | True si tema oscuro activo |

---

## Sistema de theming

La ventana principal aplica un QSS global generado en `apply_theme_settings()`:
- **12 temas de color** en `c.THEME_COLOR_MAP` (blue, green, red, orange, purple, yellow, dark-blue, gray, cyan, midnight, cherry, ocean)
- **2 modos** de apariencia: Dark / Light
- El color de acento se propaga a todos los widgets vía QSS (botones, tabs, bordes, pills)
- `blend_colors()` y `desaturate_color()` de `utils/colors.py` generan fondos con tinte cromático sutil
- Background image: `VisualLabel` overlay con zoom/offset/opacity desde config
- Sticker / marca de agua: se renderiza en la tarjeta central de PlayTab (`VersionContainerCard`) con la configuración de Ajustes → Apariencia y `adventure_characters.png` como respaldo; no hay overlay flotante
- Creeper watermark: `CreeperWatermarkWidget` en esquina inferior derecha (38% opacity)

---

## Sistema de iconos

- **Vectoriales en runtime** (`utils/voxel_icons.py`): todos los iconos de la UI se dibujan con `QPainter` y toman el color de acento del tema activo. Nunca usar PNGs para iconos de UI.
- **Imágenes de assets** (`utils/image_manager.py`): `ImageManager` con caché LRU (50 entradas); soporta PNG, SVG; fallback a `/app/bin/` en Flatpak; `get_tinted_icon` para colorización dinámica.
- **Resolve de rutas** (`utils/resource_path.py`): `resource_path()` resuelve relativo al proyecto en dev y a `sys._MEIPASS` en bundle PyInstaller.

---

## DRM Mod — mcpelauncher-updates

Las versiones MC ≥ 1.21.30 instaladas desde Google Play requieren el mod DRM (`libmcpelauncher-updates.so`). El launcher gestiona este flujo completo:

1. Al seleccionar versión: comprueba `install_source` (`.install_source` metadata)
2. Si `google_play` y DRM faltante: bloquea lanzamiento y ofrece instalar
3. `install_drm_mod()`: resuelve la última release vía API de GitHub de [CianovaTeam/mcpelauncher-updates](https://github.com/CianovaTeam/mcpelauncher-updates) (`DRMInstallWorker`), descarga y extrae en `mods/mcpelauncher-updates/{tag}/{arch}/`, eliminando versiones anteriores del mod
4. `_ensure_drm_token()`: crea `mcpelauncher-updates-oss.pass` (bypass token)
5. `_ensure_credential_helper()`: genera script bash `mcpelauncher-ui-qt` que lee `playdl.conf` y retorna credenciales en formato `CRED=email:token`

---

## Tests

```bash
# Ejecutar la suite completa sin display (como en CI):
QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q

# Fixture principal: conftest.py
#   - init_logger (session): logger en tmpdir
#   - tmp_config: ConfigManager sobre JSON temporal
```

Los tests **no requieren display**: la suite usa `QT_QPA_PLATFORM=offscreen` para los tests de GUI y mocks para la lógica de red. `test_syntax.py` valida la sintaxis de todos los módulos Python sin importarlos y `tests/` contiene 39 módulos de test más `conftest.py`.

---

## CI/CD (`.github/workflows/`)

### `ci.yml` — PR y push
Corre en cada PR y en push a `mainqt6` / `feature/**` (y `workflow_dispatch`):
1. `tests`: matrix Python 3.12/3.13 → `compileall -q src scripts` + `pytest` con `QT_QPA_PLATFORM=offscreen` (instala libs EGL/GL/XKB/D-Bus/fontconfig).
2. `lint`: `ruff check --select E9,F63,F7,F82 src scripts tests` + `actionlint` sobre todos los workflows.

### `codeql.yml` — análisis de seguridad
CodeQL (`security-extended`) en push/PR a `mainqt6` y semanal (lunes 03:30 UTC).

### `nightly.yml` — smoke de empaquetado
Diario 04:00 UTC: tests + `python -m PyInstaller CianovaLauncherMCPE.spec`, verifica el binario y sube el bundle como artefacto 7 días. Detecta specs rotos sin esperar a un release.

### Dependabot
`.github/dependabot.yml`: PRs semanales agrupadas para `github-actions` y `pip`.

### `release.yml` — publicación de versión
Flujo del workflow de release (tag `v*` o `workflow_dispatch`):
0. `validate` (gate): tests + `compileall` + comprobación de `## [X.Y.Z]` en Changelog. `release` depende de este job.
   Serializado con `concurrency: { group: release }`; `publish` corre en el environment `release` (admite required reviewers).
1. Build PyInstaller → `dist/CianovaLauncherMCPE/`
2. Descarga binarios mcpelauncher de repositorio `mcpelauncher-bins`
3. Build Flatpak → `CianovaLauncher.flatpak`
4. Package portable → `CianovaLauncher-vX.X.X.tar.gz`
5. Build AppImage firmado (x86_64)
6. GitHub Release con todos los assets
7. Deploy Flatpak repo a `CianovaTeam/flatpak-app` (main, Pages) + dual-write `version.json` (gh-pages + flatpak-app)

El `version.json` en `gh-pages` soporta campo `hotfix`:
```json
{
  "latest_version": "3.2",
  "prerelease": false,
  "hotfix": { "id": "unique-id", "title": "...", "body": "...", "force": false }
}
```

> **Migración repositorio Flatpak (ADR-0007, 2026-10-29):** el repo binario vive ahora en
> `CianovaTeam/flatpak-app` (GitHub Pages, `https://cianovateam.github.io/flatpak-app/repo_dist`).
> El deploy del workflow escribe allí; `version.json` se escribe en **ambos lados** (gh-pages
> para builds antiguos, flatpak-app para builds nuevos) vía secret `FLATPAK_APP_TOKEN`.

---

## Documentación de referencia

| Doc | Descripción |
|-----|-------------|
| [Docs/ARCHITECTURE.md](Docs/ARCHITECTURE.md) | Capas, diagramas, modos de binarios, decisiones de diseño |
| [Docs/USAGE.md](Docs/USAGE.md) | Setup dev, builds, tests, CLI, debug, estructura de config |
| [Docs/API_REFERENCE.md](Docs/API_REFERENCE.md) | Firmas completas de funciones y clases |
| [Docs/CONTRIBUTING.md](Docs/CONTRIBUTING.md) | Convenciones, workflow PR, checklist |
| [Docs/Changelog.md](Docs/Changelog.md) | Historial de cambios detallado |

---

*Última revisión: 2026-12-27 — verificada contra el estado actual del repositorio. Trabajo 4.0.0 sin publicar en curso; ver `Docs/HANDOFF.md` para el estado de preparación del próximo desarrollo.*
