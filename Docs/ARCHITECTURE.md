# 🏗️ ARCHITECTURE.md — CianovaLauncher

> Referencia arquitectónica detallada. Para instrucciones de agentes IA ver [`/AGENTS.md`](../AGENTS.md).
> **Vigencia:** documentación revisada el 2026-12-27 contra el estado actual del repositorio. Las decisiones de diseño están formalizadas como ADRs en [`Docs/adr/`](adr/).

---

## 1. Vista de capas

```
┌─────────────────────────────────────────────────────────────────────┐
│                         main.py (Entry Point)                       │
│  Pre-init (QT_SCALE_FACTOR) → QApplication → CianovaLauncherApp    │
└───────────────────────────────────┬─────────────────────────────────┘
                                    │
            ┌───────────────────────▼──────────────────────┐
            │         gui/main_window.py                   │
            │  CianovaLauncherApp (QMainWindow)            │
            │  AnimatedTabWidget + AnimatedTabBar          │
            │  HamburgerNavMenu (compact < 590px)          │
            └───┬──────────┬──────────┬────────────────────┘
                │          │          │
     ┌──────────▼──┐  ┌────▼────┐  ┌─▼───────────────────┐
     │  gui/tabs/  │  │gui/     │  │  core/              │
     │  (5 tabs +  │  │dialogs  │  │  (lógica de negocio) │
     │ 4 subvistas)│  │         │  │                      │
     └──────────┬──┘  └────┬────┘  └─┬───────────────────┘
                │          │         │
                └────────┐ │ ┌───────┘
                         ▼ ▼ ▼
                ┌──────────────────┐
                │    utils/        │
                │  logger          │
                │  process_utils   │
                │  colors          │
                │  image_manager   │
                │  voxel_icons     │
                │  safe_archive    │
                │  resource_path   │
                └──────────────────┘
                         │
                ┌────────▼─────────┐
                │   src/langs/     │
                │  *.json (7 lang) │
                └──────────────────┘
```

**Principio de dependencias:** `utils/ ← core/ ← gui/`. Los módulos de `core/` no crean widgets Qt (excepción: `install_ops.py` que contiene `SleekVersionCard`, un widget-data híbrido; y `ui_utils.py` que contiene layouts Qt reutilizables). Los módulos de `gui/` nunca deben ser importados desde `core/`.

---

## 2. Módulo de constantes y anti-circular imports

`src/constants.py` es el **namespace único** de toda la aplicación:

```python
# Al final de constants.py:
from .core.values import *       # MODE_BIN_*, STYLE_*, MODE_INSTALL_*
from .core.config_keys import *  # CONFIG_KEY_*, LAUNCH_ACTION_*
from .core.ui_strings import *   # UI_* fallback strings

# Y la función de traducción (overrideada por language_manager al inicio):
t = _t_fallback  # sustituida por c.t = lambda key, **kw: _translate(key, **kw)
```

**Grafo de dependencias (hoja = sin imports de proyecto):**

```
values.py        ──── (hoja)
config_keys.py   ──── (hoja)
ui_strings.py    ──── imports values.py solamente
                       │
constants.py     ←─────┘ (re-exporta todo)
                       │
language_manager ←─────┘ (registra c.t en runtime)
```

> **Regla:** Si un módulo nuevo necesita una constante de modo o clave de config, **no la definas allí**. Agrégala a `values.py` o `config_keys.py` y accede vía `c.NOMBRE`.

---

## 3. Configuración — ConfigManager

**Archivo:** `src/core/config_manager.py`

```
JSON en disco
    │
    ▼ load_config()
  deep merge con default_config
    │
    ▼ self.config (dict en memoria)
    │
    ├─ get(key, default) ─── thread-safe (RLock)
    ├─ set(key, value)   ─── thread-safe + debounce 400ms → save()
    └─ save_config()     ─── escritura inmediata (sin debounce)
```

**Rutas del archivo de config:**

| Contexto | Ruta |
|----------|------|
| Local (no Flatpak) | `~/.local/share/mcpelauncher/cianovalauncher-config.json` |
| Flatpak | `~/.var/app/org.cianova.Launcher/data/cianovalauncher-config.json` |

**Migración de config antigua:** Si existe `config.json` (formato viejo), `ConfigManager.__init__` lo carga y lo migra al nuevo formato.

### Estructura del JSON de config (campos clave)

```json
{
  "binary_paths": {
    "client":    "/ruta/mcpelauncher-client",
    "extract":   "/ruta/mcpelauncher-extract",
    "signin_ui": "/ruta/playdl-signin-ui-qt",
    "gplaydl":   "/ruta/gplaydl",
    "gplayver":  "/ruta/gplayver",
    "error":     "/ruta/mcpelauncher-error",
    "webview":   "/ruta/chromium-webview",
    "msa_daemon":"/ruta/msa-daemon"
  },
  "mode":                  "system|local_script|custom|flatpak",
  "install_mode":          "local|local_own|local_shared|flatpak_custom",
  "language":              "en|es|fr|it|pt|ca|de",
  "appearance_mode":       "Dark|Light",
  "color_theme":           "blue|green|red|orange|purple|yellow|dark-blue|gray|cyan|midnight|cherry|ocean",
  "accepted_terms":        true,
  "initial_setup_complete":true,
  "last_version":          "1.21.0.3",
  "profiles":              ["Default"],
  "current_profile":       "Default",
  "versions_order":        ["1.21.0.3", "1.20.0.1"],
  "launch_action":         "close|hide|none",
  "discord_rpc_enabled":   false,
  "nvidia_prime":          false,
  "zink_mode":             false,
  "force_opengl":          false,
  "force_gles32":          false,
  "disable_vsync":         false,
  "force_discrete_gpu":    false,
  "gamemode_enabled":      false,
  "custom_env_enabled":    false,
  "custom_env_vars":       "",
  "ui_scale":              "1.0",
  "play_sidebar_collapsed": false,
  "window_size":           "700x550",
  "bg_path":               "",
  "bg_opacity":            100,
  "bg_zoom":               100,
  "bg_x":                  0,
  "bg_y":                  0,
  "sticker_mode":          false,
  "section_opacity":       85
}
```

---

## 4. Modos de binarios (`CONFIG_KEY_MODE`)

El modo determina cómo se construye el comando de lanzamiento de `mcpelauncher-client`.

| Modo | Valor const | Comportamiento |
|------|-------------|----------------|
| Sistema | `MODE_BIN_SYSTEM` | `["mcpelauncher-client", "-dg", vpath]` — binario en `$PATH` |
| Local Script | `MODE_BIN_LOCAL` | Equivalente a Custom con carpeta `bin/` del proyecto |
| Personalizado | `MODE_BIN_CUSTOM` | `[config.binary_paths.client, "-dg", vpath]` — path explícito |
| Flatpak | `MODE_BIN_FLATPAK` | `["flatpak", "run", fid, "-dg", vpath]` |

**Nota Flatpak-dentro-de-Flatpak:** Si `running_in_flatpak=True` y `MODE_BIN_FLATPAK`, el launcher usa `flatpak-spawn --host` para escapar al sandbox. Si `flatpak-spawn` no está disponible, cae a `/app/bin/mcpelauncher-client`.

**Binarios esperados en `bin/` o rutas configuradas:**

| Binario | Función |
|---------|---------|
| `mcpelauncher-client` | Motor principal del juego (C++) |
| `mcpelauncher-extract` / `extract_apk` | Extractor de APK |
| `gplaydl` | Descargador de Google Play |
| `gplayver` | Verificador de versiones de Google Play |
| `playdl-signin-ui-qt` / `mcpelauncher-sign-in` | UI de login con Google |
| `mcpelauncher-error` | Handler de errores del motor |
| `msa-daemon` | Microsoft Authentication Service (Xbox) |
| `chromium-webview` / `QtWebEngineProcess` | WebView embebido |

---

## 5. Modos de instalación de datos (`CONFIG_KEY_INSTALL_MODE`)

| Modo | Valor const | Ruta de datos activa |
|------|-------------|----------------------|
| Local | `MODE_INSTALL_LOCAL` | `~/.local/share/mcpelauncher/` |
| Propio Flatpak | `MODE_INSTALL_OWN` | `~/.var/app/org.cianova.Launcher/data/mcpelauncher/` |
| Compartido | `MODE_INSTALL_SHARED` | `~/.var/app/com.mcpelauncher.MCPELauncher/data/mcpelauncher/` |
| Custom Flatpak | `MODE_INSTALL_FLATPAK` | Ruta customizada |

`detect_installation(app)` en `install_ops.py` evalúa qué directorios existen y actualiza `app.active_path`.

---

## 6. Sistema de perfiles

Los perfiles aislan los datos de juego de cada usuario sin duplicar versiones.

```
~/.local/share/mcpelauncher/          ← app.active_path
├── versions/                          ← compartidas entre perfiles
│   ├── 1.21.0.3/
│   └── 1.20.0.1/
├── profiles/
│   ├── Default/
│   │   └── games/
│   │       └── com.mojang/
│   │           ├── minecraftWorlds/
│   │           └── Screenshots/
│   └── Supervivencia/
│       └── games/
│           └── com.mojang/
├── games → profiles/Default/games    ← symlink activo (cambia con switch_profile)
├── mods/
└── cianovalauncher-config.json
```

**Código relevante:**
- `profiles.py::ensure_profile_system(app)` — crea estructura inicial, migra `games/` existente
- `profiles.py::apply_profile_symlink(app, profile)` — actualiza el symlink; retorna `False` en sistemas sin soporte de symlinks (ej. FAT32)
- `profiles.py::switch_profile(app, profile)` — aplica symlink + actualiza config + refresca UI
- `app.profiles_supported` — si `False`, el sistema de perfiles queda deshabilitado en la UI

---

## 7. Sistema de versiones

### Resolución de versión (`resolve_version`)
Dado un directorio de versión instalada, extrae el string semver usando 4 estrategias en cascada:

1. `version_name.txt` o `version.txt` en la raíz del directorio
2. Nombre del directorio si es semver válido (`1.21.0.3`)
3. Scan de `resource_packs/vanilla_X.Y.Z/manifest.json` → `header.min_engine_version`
4. `packs/vanilla/manifest.json` → fallback directo

### Orden de versiones
Se persiste en `config["versions_order"]` (lista de nombres). Las versiones no en la lista se añaden al final ordenadas por nombre (descendente).

### Drag & Drop de reordenamiento
`SleekVersionCard` en `install_ops.py` implementa D&D en modo edición (`play_tab._is_edit_mode`). Al hacer drop, actualiza `config["versions_order"]` y llama `config_manager.flush()` + `refresh_version_list(app)`.

### Metadata de install source
Archivo `.install_source` en el directorio de cada versión:
```json
{ "source": "google_play", "installed_at": "2026-10-10T12:00:00" }
```
Usado por `launch_game()` para determinar si aplicar mod DRM.

---

## 8. Sistema de mods (addon_manager)

```
~/.local/share/mcpelauncher/mods/
├── mods_config.json              ← { "mod_basename": true/false } (launch state)
├── moddb_cache.json              ← caché local del moddb.json de GitHub
├── mcpelauncher-updates/         ← mod DRM (estructura especial)
│   └── v1.0.0/
│       └── x86_64/
│           └── libmcpelauncher-updates.so
├── zoom/
│   └── x86_64/
│       └── libzoom.so
└── fullbright/
    └── libfullbright.so
```

**Puntos clave:**
- Los mods `.so.disabled` están deshabilitados (no se pasan a `-m`)
- El launcher pasa directorios (no archivos) al flag `-m` de `mcpelauncher-client`
- El mod DRM se excluye de versiones APK (sólo se carga con versiones Google Play)
- `moddb_cache.json` se actualiza desde `ModDBFetchWorker(QThread)` cada vez que el usuario abre el gestor de recursos

---

## 9. Google Play Integration

**Archivo:** `src/core/google_integration.py`

```
check_google_session(app)
  └─ busca playdl.conf / token_cache.conf en:
      1. app.active_path
      2. os.getcwd()
      3. ~/.config/mcpelauncher/

[No hay sesión] → launch_google_login(app) → QProcess(gplaydl --login o signin-ui)

[Hay sesión] → download_and_install_google(app, version, signals)
  └─ InstallSignals(QObject): progress(int), status(str), finished(bool, str)
      ├─ QProcess(gplaydl --download version_code)
      ├─ process_apk(app, apk_path, version_name)
      └─ _write_install_source(version_dir, "google_play")
```

**Avisos de compatibilidad:** `VERSION_WARNINGS_URL` en `constants.py` apunta a un JSON con advertencias por versión. El launcher las muestra al seleccionar versión en el desplegable de Google Play.

---

## 10. Sistema de UI animado

### AnimatedTabBar (main_window.py)
Dibujado completamente con `QPainter` (`paintEvent`). No usa QSS para el tab bar.
- **Sliding indicator:** `QPropertyAnimation(b"indicatorRect")` — 240ms, OutCubic
- **Sink tactile:** `QPropertyAnimation(b"sinkFactor")` — 180ms, InOutQuad, keyframes 0→1→0
- **Hover fade:** `QPropertyAnimation(b"hoverOpacity")` — 140ms, OutQuad
- **Compact mode:** < 590px → anima `b"compactOpacity"` (0→1) y muestra hamburger ☰
- **Profile pill:** siempre visible en top-right (se oculta en compact mode); Steve avatar con glow/shadow

### AnimatedTabWidget
- Transición entre tabs: cross-fade (opacity 0→1) + slide 24px en la dirección del cambio
- `QParallelAnimationGroup`: 220ms, OutCubic
- Cleanup del `QGraphicsOpacityEffect` al finalizar para evitar leaks

### FlowLayout (ui_utils.py)
Layout personalizado que wrappea pills/indicadores en la cabecera de PlayTab. Un `QSpacerItem(Expanding)` dentro separa items izquierda (estado) de items derecha (selectors).

### ResponsiveGridLayout (ui_utils.py)
Grid de columnas uniformes que se expanden al 100% del ancho. Usado en tools_tab y versiones en modo grid.

### Pestaña Logs (tabs/logs_tab.py)
El 5º tab registrado en `main_window.py`:
- **Lectura incremental por chunks:** el archivo de log activo se lee en bloques; el timer `_live_timer` se pausa cuando el tab no está visible (smart throttling).
- **Combo de logs por timestamp:** permite cambiar entre la sesión activa y logs históricos.
- **Indicadores de sesión:** verde = sesión activa (crecimiento en vivo), gris = logs históricos.
- Cobertura de test: `tests/test_logs_tab.py` (usa `QApplication` offscreen).

### Pestaña Jugar (tabs/play_tab.py y submódulos)
- **PlayTab** (`play_tab.py`) contiene el selector de versiones, la cabecera adaptable y la coordinación de paneles. Los widgets de tarjeta viven en `play_cards.py` y los del panel lateral en `play_sidebar_widgets.py`.
- **Paneles colapsables:** el sidebar izquierdo (`PlaySidebarCard`) y el panel derecho de Novedades/Accesos rápidos se contraen a un riel estrecho; el estado se persiste en `play_sidebar_collapsed` y `play_right_panel_collapsed`.
- **Marca de agua:** `VersionContainerCard` muestra como marca de agua el sticker configurado en Ajustes → Apariencia (imagen o texto, con esquina, distancia, zoom y opacidad) y usa `adventure_characters.png` como respaldo.
- **Noticias:** `NewsCarouselCard` consume `news_service.py` / `news_workers.py` (ver ADR-0009).

### Optimizaciones de rendimiento
- **Lazy-loading** de tarjetas en ToolsTab (~1s menos en arranque en frío).
- **Raster caching en memoria** de wallpapers/watermarks (`AboutHeroCard`, `ToolsHeroBannerWidget`, `SteveWatermarkWidget`, `ToolCardWidget`) — evita repintar `QPainter` en cada evento.
- **Smart throttling de timers:** widgets ocultos pausan sus animaciones (`LuminescentPlayButton`, `InstallGlowButton`, `_live_timer` de Logs).
- **Shutdown limpio:** `closeEvent` hace `wait()`/`quit()` de workers activos antes de salir.

### Diálogos de archivos nativos (utils/dialogs.py)
`ask_open_filename_native`, `ask_save_filename_native`, `ask_directory_native`, `ask_open_filenames_native`. Intentan **zenity** primero (respeta el theming GTK del host, útil en sandbox Flatpak) y caen a `QFileDialog` nativo si no está disponible.

---

## 11. Logger

**Archivo:** `src/utils/logger.py`

Singleton `Logger` basado en `logging.getLogger("CianovaLauncher")` + `RotatingFileHandler`:
- **Max por archivo:** 5 MB
- **Max archivos:** 30 (elimina los más viejos)
- **Naming:** `CianovaLauncher_YYYYMMDDHHMMSS_N.log`
- **Flatpak aware:** logs en `~/.var/app/{id}/data/mcpelauncher/logs/` o `~/.local/share/mcpelauncher/logs/`
- `logger.open_game_output("a")` retorna file handle para redirigir stdout/stderr del juego al mismo log

---

## 12. Flatpak — Detalles técnicos

### Manifiesto (`org.cianova.Launcher.yml`)
- Runtime: `org.kde.Platform//6.10` + `io.qt.qtwebengine.BaseApp//6.10`
- Módulos extra compilados: `libevdev-1.13.1`, `libzip-1.11.3`, `protobuf`
- Librerías excluidas del bundle PyInstaller por conflicto con runtime:
  - `libharfbuzz.so.0` (bundle v8 vs. runtime v11)
  - `libssl.so.3`, `libcrypto.so.3` (bundle v3.0.x vs. runtime v3.2+)
- `LD_LIBRARY_PATH` se limpia al lanzar el juego para evitar conflictos Qt6 bundle vs. runtime

### Permisos Flatpak
```
--socket=x11,wayland             ← display
--share=ipc,network              ← IPC + internet
--device=dri,all                 ← GPU + dispositivos
--filesystem=home                ← acceso completo al home
--socket=pulseaudio              ← audio
--socket=session-bus,system-bus  ← D-Bus
--talk-name=org.freedesktop.Flatpak  ← para flatpak-spawn
--talk-name=org.freedesktop.portal.* ← accesos a FileChooser/Config/Settings via portals
--system-talk-name=org.freedesktop.portal.* ← portals de sistema
--talk-name=com.feralinteractive.GameMode ← gamemode
--filesystem=xdg-run/discord-ipc-0  ← Discord RPC
--persist=.mcpelauncher          ← datos propios en el sandbox
--filesystem=xdg-run/.flatpak-info:ro (ver manifiesto) ← info del host
```
> Fuente de verdad: `finish-args` en `org.cianova.Launcher.yml`. El manifiesto además exporta env-vars Qt (`QT_QUICK_BACKEND=software`, rutas QML, `QTWEBENGINE_CHROMIUM_FLAGS`) vía `cianova-launcher.sh`.

### Sistema de hotfix (`version.json` repositorio flatpak-app)
El workflow de Release recibe inputs `is_hotfix`, `hotfix_reason`, `hotfix_force`. Al publicar, actualiza `version.json` en **ambos lados** con un bloque opcional:
```json
"hotfix": { "id": "hf-<sha1[12]>", "title": "...", "body": "...", "force": false }
```
`src/core/update_checker.py` parsea ese campo de forma asíncrona (`QNetworkAccessManager`) y, si existe, muestra el aviso; el flag `force` lo hace bloqueante. `UPDATE_CHECK_URL` y `UPDATE_CHECK_INTERVAL` (21600 s / 6 h) están en `constants.py`. Si la consulta falla por red o JSON inválido, se limpia el último timestamp para reintentar en el siguiente poll (30 min) o al volver a abrir la app.

> **Ubicación:** la fuente nueva es `https://cianovateam.github.io/flatpak-app/version.json`
> (repositorio dedicado `CianovaTeam/flatpak-app`, ADR-0007); durante la transición también se
> actualiza el espejo `https://cianovalauncher.org/version.json` para builds antiguos.

### Feed de noticias (`cianova-news`, ADR-0009)

El carrusel `NOVEDADES` del PlayTab se alimenta de un repositorio estático independiente:

```
CianovaTeam/cianova-news
├── news.json                 índice (máx. 50; el launcher filtra y limita)
├── news/<id>.md              documento completo con front matter JSON
├── scripts/                  scraper de Mojang + importadores de Cianova
└── .github/workflows/        scrape diario, add manual, sync de releases, validate
```

Flujo en el launcher:

```
main_window._check_news()  (arranque +4.5 s, luego poll cada 30 min; fetch real cada 6 h)
   └─ NewsIndexWorker(QThread)
        └─ NewsService.fetch_index()
             ├─ GitHub Pages  https://cianovateam.github.io/cianova-news/news.json
             ├─ jsDelivr      cdn.jsdelivr.net/gh/CianovaTeam/cianova-news@main/news.json
             └─ caché         ~/.cache/mcpelauncher/news/index.json
   └─ loaded → play_tab.card_right_top.refresh_from_service()
        ├─ NewsService.get_items(filter, lang, limit)
        ├─ imágenes: NewsImageWorker → images/<sha1>.<ext> (solo https + hosts permitidos)
        └─ clic → NewsFeedDialog
             └─ NewsDocWorker → docs/<id>.md (máx. 10, LRU) → QTextBrowser.setMarkdown()
```

- **Filtro** (`news_filter`): `none` | `minecraft` | `cianova` | `both` (default). Se
  cambia en Ajustes → General y refresca el carrusel sin red.
- **i18n**: el índice trae `title`/`summary` por idioma (`es`/`en`); el launcher usa
  el idioma activo y cae a `es` y luego `en`.
- **Seguridad**: `doc` debe empezar por `news/`, sin `..`; las imágenes solo se
  descargan por `https` desde `launchercontent.mojang.com`, `raw.githubusercontent.com`,
  `cdn.jsdelivr.net`, `cianovalauncher.org` o `cianovateam.github.io`, con límite de 2 MB.
- **Sin red**: primero se pinta la caché; si no existe, se muestran cuatro textos
  locales de bienvenida. El arranque nunca espera a la red.
- **Atribución**: los resúmenes de Minecraft usan solo el intro de
  [Minecraft Wiki](https://es.minecraft.wiki/) (CC BY-NC-SA 3.0) con enlace y crédito
  en cada documento; las imágenes se enlazan desde el CDN de Mojang.

---

## 13. Packaging y distribución

### PyInstaller (build.sh → CianovaLauncherMCPE.spec)
```
dist/CianovaLauncherMCPE/
├── CianovaLauncherMCPE  ← ejecutable principal
└── _internal/           ← librerías bundleadas
```

### Flatpak (build-flatpak.sh → org.cianova.Launcher.yml)
```
flatpak build-bundle → CianovaLauncher.flatpak
                     → CianovaLauncher.flatpakrepo (repositorio)
```

### AppImage (release.yml)
- Firmado con GPG
- Solo x86_64 por ahora
- Update information embebida (`gh-releases-zsync|CianovaTeam|CianovaLauncher-mcpelauncher|latest|CianovaLauncher-*-x86_64.AppImage.zsync`) y asset `.zsync` publicado junto al AppImage para autoactualización con **GearLever** / **AppImageUpdate**
- Autoactualización desde el launcher: `UpdateChecker` → botón *Actualizar* → `self_update.LauncherUpdateWorker` descarga el AppImage de la release, valida cabecera ELF/AppImage, reemplaza el archivo con `os.replace`, lo relanza y cierra el proceso actual

### Portable tar.gz
```
CianovaLauncher-vX.Y.Z.tar.gz
└── CianovaLauncher-vX.Y.Z/
    ├── CianovaLauncherMCPE  ← ejecutable principal
    ├── _internal/           ← librerías bundleadas
    ├── bin/                 ← binarios mcpelauncher pre-compilados
    ├── lib/                 ← libsqliteX.so, gamecontrollerdb.txt
    └── CianovaLauncher.sh   ← script de lanzamiento
```

### Actualización automática (`src/core/self_update.py`)
- `detect_install_kind()` distingue `flatpak`, `appimage` (variable `APPIMAGE`), `portable` (build congelado con `CianovaLauncher.sh` + `_internal`) y `unknown`.
- Portable: descarga `CianovaLauncher-vX.Y.Z.tar.gz` a un directorio temporal hermano, extrae con filtro seguro de `tarfile`, valida la carpeta `CianovaLauncher-vX.Y.Z/` y lanza un helper `/bin/sh` desacoplado que espera el cierre del proceso, intercambia las carpetas (con rollback) y arranca el nuevo `CianovaLauncher.sh`.
- AppImage: descarga `CianovaLauncher-vX.Y.Z-x86_64.AppImage` junto al AppImage actual, valida los magic bytes, lo reemplaza atómicamente y lo relanza.
- El progreso se muestra en `ProgressDialog` (`set_progress(received, total)`); los errores ofrecen la descarga manual desde `UPDATE_PAGE_URL`. Flatpak y builds dev siguen abriendo la web oficial.

---

## 14. Decisiones de diseño documentadas

### ¿Por qué `app_logic.py` es una fachada?
El módulo re-exporta funciones de `version_ops`, `profiles`, `google_integration`, `hardware`, `dependencies` y `ui_utils` al final con `from .X import Y`. Esto permite que `gui/main_window.py` importe `from src.core import app_logic` y use `app_logic.launch_game`, `app_logic.get_installed_versions`, etc. sin conocer los sub-módulos. Es un patrón **Facade** aplicado a nivel de módulo Python.

### ¿Por qué `install_ops.py` tiene `SleekVersionCard` (un widget)?
Históricamente era el módulo de "operaciones de instalación" puro. El widget `SleekVersionCard` se añadió aquí porque gestiona tanto la UI de la tarjeta como la lógica de selección y D&D. Es una deuda técnica conocida; en una refactorización ideal, la UI debería estar en `gui/` y la lógica en `core/`.

### ¿Por qué symlinks para perfiles?
El motor `mcpelauncher-client` tiene hardcodeada la búsqueda de datos en una ruta relativa (`games/com.mojang/`). Los symlinks permiten swapear el directorio de datos activo sin parchear el motor.

### ¿Por qué debounce de 400ms en ConfigManager?
El slider de escala de UI y otros controles emiten múltiples `valueChanged` signals en rápida sucesión. Sin debounce, cada movimiento del slider haría una escritura a disco. El debounce agrupa los cambios en una sola escritura final.

### ¿Por qué `LD_LIBRARY_PATH` se limpia al lanzar el juego en Flatpak?
El bundle PyInstaller incluye Qt6 en `_internal/` para que el launcher funcione. Pero `mcpelauncher-client` también usa Qt6 (del runtime KDE 6.10). Si `LD_LIBRARY_PATH` apuntase al Qt6 del bundle (versión más antigua), `mcpelauncher-client` fallaría con errores de ABI. Limpiando `LD_LIBRARY_PATH`, el juego resuelve todas las librerías exclusivamente del runtime.

### ¿Por qué `os.execve` como fallback a `subprocess.Popen`?
En entornos muy restrictivos (algunos sistemas con `seccomp` tight), `fork()+exec()` de `subprocess.Popen` puede ser bloqueado por `PermissionError`. `os.execve` reemplaza el proceso actual (sin fork), que suele estar permitido. Si se usa `execve`, el launcher termina (es un `exec`), así que esta rama sólo es relevante cuando `launch_action == "close"` sería el comportamiento de todos modos.

---

*Documentación técnica de CianovaLauncher — última revisión: 2026-12-27.*
