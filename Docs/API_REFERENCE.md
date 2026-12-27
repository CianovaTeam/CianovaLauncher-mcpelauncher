# 📚 API_REFERENCE.md — CianovaLauncher

> Referencia de módulos, clases y funciones clave. Para arquitectura general ver [ARCHITECTURE.md](ARCHITECTURE.md).

---

## `src/constants.py`

Namespace central de toda la aplicación. Re-exporta desde sub-módulos.

### Constantes principales

| Constante | Tipo | Valor | Descripción |
|-----------|------|-------|-------------|
| `APP_NAME` | str | `"CianovaLauncher"` | Nombre de la aplicación |
| `VERSION_LAUNCHER` | str | `"0.0.0-dev"` en desarrollo | Versión en ejecución, estampada desde el tag `vX.Y.Z` en CI (`src/build_info.py`) |
| `DEFAULT_FLATPAK_ID` | str | `"org.cianova.Launcher"` | App ID del Flatpak |
| `CONFIG_FILE_NAME` | str | `"cianovalauncher-config.json"` | Nombre del archivo de config |
| `VERSIONS_DIR` | str | `"versions"` | Directorio de versiones |
| `MODS_DIR` | str | `"mods"` | Directorio de mods |
| `PROFILES_DIR` | str | `"profiles"` | Directorio de perfiles |
| `LOCAL_SHARE_DIR` | str | `".local/share/mcpelauncher"` | Path relativo al home en modo local |
| `FLATPAK_DATA_DIR` | str | `".var/app"` | Path relativo al home para datos Flatpak |
| `UPDATE_CHECK_URL` | str | URL | Endpoint para verificar actualizaciones |
| `VERSION_MANIFEST_URL` | str | URL template | Manifiesto de versiones por arquitectura |
| `THEME_COLOR_MAP` | dict | `{name: hex}` | Mapa de 12 temas de color disponibles |
| `DEPENDENCY_MAP` | dict | `{manager: [pkgs]}` | Paquetes requeridos por APT/DNF/PACMAN |

### Función de traducción

```python
c.t(key: str, **kwargs) -> str
```
Traduce una clave UI al idioma activo. Si la clave no existe, retorna `!key!` o el valor de la constante Python correspondiente.

---

## `src/core/config_manager.py`

### `ConfigManager`

```python
class ConfigManager:
    def __init__(self, config_file: str, old_config_file: str = None)
```

Gestiona la configuración JSON con merge automático, migración de config antigua y guardado con debounce (400ms).

#### Métodos principales

```python
def get(self, key: str, default=None) -> Any
```
Retorna el valor de la clave en el config activo, o `default` si no existe.

```python
def set(self, key: str, value: Any) -> None
```
Establece un valor y programa un guardado diferido (debounce 400ms). Thread-safe.

```python
def save_config(self) -> None
```
Guarda el config actual al disco inmediatamente (sin debounce).

```python
def load_config(self) -> dict
```
Carga el archivo JSON, hace merge con `default_config` y retorna el config resultante.

---

## `src/core/app_logic.py`

Módulo orquestador. Todas las funciones reciben `app` (instancia de `CianovaLauncherApp`).

```python
def launch_game(app) -> None
```
Lanza el juego con la versión seleccionada. Construye el comando con binarios + mods activos + env vars.

```python
def launch_from_args(app, version: str) -> None
```
Lanza directamente una versión pasada por CLI. El argumento real es **`--version <nombre>`** (parseado en `gui/main_window.py::run`, no en `main.py`); no existe un flag `--launch`.

```python
def disable_shaders(app) -> None
```
Edita `options.txt` para resetear `graphics_mode` a 0 (desactiva shaders).

```python
def check_drm_alert(app) -> None
```
Verifica si la versión instalada desde Google Play necesita el mod DRM y ofrece instalarlo.

---

## `src/core/version_ops.py`

```python
def get_installed_versions(app) -> list[str]
```
Retorna lista ordenada de nombres de carpetas en `versions/`. Respeta el orden guardado en config.

```python
def resolve_version(app, version_name: str) -> str | None
```
Retorna la ruta absoluta al directorio de una versión, o `None` si no existe.

```python
def read_install_source(version_dir: str) -> str | None
```
Lee el archivo `.install_source` y retorna `"google_play"`, `"apk"`, o `None`.

---

## `src/core/profiles.py`

```python
def ensure_profile_system(app) -> None
```
Crea el directorio de perfiles y el perfil "Default" si no existen. Migra `games/` existente.

```python
def apply_profile_symlink(app, profile: str) -> bool
```
Actualiza el symlink `games/ → profiles/{profile}/games/`. Retorna `True` si éxito.

```python
def switch_profile(app, profile: str) -> None
```
Cambia el perfil activo: actualiza symlink, config y refresca la UI.

---

## `src/core/google_integration.py`

```python
def check_google_session(app) -> bool
```
Verifica si hay una sesión activa de Google Play buscando `playdl.conf` o `token_cache.conf`.

```python
def start_signin_flow(app) -> None
```
Lanza la UI de login de Google (`mcpelauncher-sign-in` o `gplaydl`) en un proceso separado.

```python
def download_version_google_play(app, version: str, signals: InstallSignals) -> None
```
Descarga una versión de Minecraft desde Google Play usando `gplaydl`. Emite signals de progreso.

### `InstallSignals(QObject)`
```python
class InstallSignals(QObject):
    progress = Signal(int)        # 0-100
    status = Signal(str)          # mensaje de estado
    finished = Signal(bool, str)  # (éxito, mensaje)
```

---

## `src/core/addon_manager.py`

```python
def load_mods_config(app) -> dict
```
Carga el JSON de configuración de mods (`mods_config.json`).

```python
def save_mods_config(app, config: dict) -> None
```
Guarda el JSON de configuración de mods de forma atómica (escribe a `.tmp` y hace `os.replace`).

```python
def get_mod_launch_state(app, mod_path: str, config: dict = None) -> bool
```
Retorna si un mod debe cargarse al lanzar el juego.

```python
def set_mod_launch_state(app, mod_path: str, enabled: bool) -> None
```
Actualiza el estado de launch de un mod y persiste el config.

```python
def get_enabled_mods_for_launch(app) -> list[str]
```
Retorna lista de paths absolutos a mods `.so` que deben cargarse al lanzar.

```python
def install_mod_from_zip(app, zip_path: str) -> bool
```
Extrae un mod desde ZIP y lo instala en el directorio `mods/`.

```python
def disable_mod(app, mod_path: str) -> str
```
Renombra el mod añadiendo sufijo `.disabled`. Retorna el nuevo path.

```python
def enable_mod(app, mod_path: str) -> str
```
Elimina el sufijo `.disabled` del mod. Retorna el nuevo path.

---

## `src/core/moddb_service.py`

```python
def fetch_moddb() -> list[dict]
```
Descarga la base de datos de mods desde GitHub (`mcpelauncher-moddb/moddb.json`).

```python
def get_cached_moddb(active_path: str) -> list[dict] | None
```
Lee la caché local del ModDB desde disco.

```python
def get_mod_info(moddb: list, name: str) -> dict | None
```
Busca un mod por nombre en la lista del ModDB.

```python
def find_asset_for_arch(mod_info: dict, arch: str) -> dict | None
```
Encuentra el asset descargable apropiado para la arquitectura actual.

```python
def detect_architecture() -> str
```
Retorna la arquitectura MCPELauncher: `"x86_64"` o `"arm64-v8a"`.

### Workers Qt

```python
class ModDBFetchWorker(QThread):
    finished = Signal(list)  # moddb data
    error = Signal(str)
```

```python
class ModInstallWorker(QThread):
    progress = Signal(int)
    status = Signal(str)
    finished = Signal(bool, str)
```

---

## `src/core/hardware.py`

```python
def check_hardware(app) -> None
```
Detecta CPU flags, versión OpenGL ES y calcula rango de compatibilidad. Actualiza labels en la UI.

```python
def get_compatibility_range(app) -> str
```
Retorna string con el rango de versiones de Minecraft compatibles según el hardware detectado.

---

## `src/core/update_checker.py`

### `UpdateChecker(QNetworkAccessManager)`

```python
def check(self, on_result: callable, custom_url: str = None) -> None
```
Consulta `version.json` de forma asíncrona.

Callback signature:
```python
def on_result(available: bool, latest_version: str, hotfix: dict | None, error: str) -> None
```

El `hotfix` dict tiene estructura:
```json
{
  "id": "string único",
  "title": "Título del hotfix",
  "body": "Descripción del fix",
  "force": false
}
```

---

## `src/core/news_service.py`

Servicio Qt-free para el feed de noticias (`CianovaTeam/cianova-news`, ADR-0009).

```python
@dataclass(frozen=True)
class NewsItem:
    id: str; type: str; title: str; summary: str
    published: str; image: str; doc: str; url: str
    version: str; source: str; has_doc: bool

def normalize_filter(value) -> str                 # none|minecraft|cianova|both
def filter_allows(filter_value: str, news_type: str) -> bool
def localized(value, lang="es") -> str             # lang → es → en
def safe_doc_path(doc: str) -> str                 # "news/<id>.md" → "<id>.md" | ""
def is_allowed_image(url: str) -> bool             # https + hosts de NEWS_ALLOWED_IMAGE_HOSTS
def parse_news_index(payload, lang="es", filter_value="both",
                     today=None, limit=None) -> list[NewsItem]
def strip_front_matter(text: str) -> str
def strip_markdown_images(text: str) -> str
```

### `NewsService`

```python
NewsService(cache_dir: str | None = None)   # default: ~/.cache/mcpelauncher/news
```

| Método | Descripción |
|---|---|
| `load_raw_index()` | JSON cacheado o `None` |
| `has_cached_index()` | ¿Existe `index.json`? |
| `get_items(filter_value, lang, limit)` | Filtra/ordena/localiza desde caché (sin red) |
| `fetch_index(timeout=8)` | Descarga el índice (Pages → jsDelivr → caché) |
| `doc_cache_path(item)` / `load_doc(item)` | Ruta y cuerpo Markdown cacheado |
| `fetch_doc(item)` | Descarga y cachea el `.md` (máx. `NEWS_MAX_DOC_BYTES`) |
| `image_cache_path(url)` / `has_image(url)` | Ruta determinista `sha1(url).ext` |
| `fetch_image(url)` | Descarga y cachea (máx. `NEWS_MAX_IMAGE_BYTES`) |
| `prune_docs()` / `prune_images()` | LRU de documentos / tope de 10 MB |

## `src/core/news_workers.py`

Workers Qt que mantienen la red fuera del hilo de UI:

```python
class NewsIndexWorker(QThread):
    loaded = Signal(list)   # list[NewsItem]
    failed = Signal(str)
    def __init__(self, service, filter_value="both", lang="es",
                 limit=c.NEWS_FEED_ITEMS, parent=None)

class NewsDocWorker(QThread):
    loaded = Signal(str)    # Markdown
    failed = Signal(str)

class NewsImageWorker(QThread):
    image_ready = Signal(str, str)  # url, ruta local ("" si falla)
```

## `src/gui/news_feed_dialog.py`

`NewsFeedDialog(parent, service, items, lang="es")` — diálogo 920×640 con lista
izquierda (miniatura + título + fecha) y detalle derecho (imagen, título, meta,
`QTextBrowser.setMarkdown`). Botones “Leer en la fuente” y “Cerrar”; detiene los
workers en `done()`/`closeEvent()`.

## `src/utils/remote_json.py`

```python
fetch_remote_json_with_cache(url, cache_filename, timeout=6, max_retries=2,
                             cache_dir=None, mirrors=(), headers=None)
build_url_list(url, mirrors=()) -> list[str]
```

Reintentos, fallback a espejos (jsDelivr) y lectura de la caché local si la red
falla. Lo usan los manifiestos de versiones, `version-warnings.json` y el índice
de noticias.

---

## `src/core/language_manager.py`

```python
def load_language(lang_code: str) -> bool
```
Carga el JSON de traducción para el código de idioma dado y registra `c.t`. Retorna `True` si éxito.

```python
def get_available_languages() -> dict[str, str]
```
Retorna `{"en": "English", "es": "Español", ...}` con los 7 idiomas disponibles.

---

## `src/core/discord_rpc.py`

### `DiscordRPC`

```python
class DiscordRPC:
    def __init__(self, app): ...
    
    @property
    def available(self) -> bool  # True si pypresence está instalado
    
    def start(self) -> None      # Inicia la conexión en thread separado
    def stop(self) -> None       # Detiene la conexión limpiamente
    def set_idle(self) -> None   # Presencia: "Browsing launcher"
    def set_playing(self, version: str) -> None  # Presencia: "Playing {version}"
```

---

## `src/utils/logger.py`

### `Logger` (Singleton)

```python
logger = Logger()  # instancia global (importar desde aquí)

logger.init(log_dir: str = None) -> None  # Llama una sola vez al inicio
logger.info(msg: str) -> None
logger.debug(msg: str) -> None
logger.warning(msg: str) -> None
logger.error(msg: str) -> None
```

Logs: `RotatingFileHandler`, 5 MB/archivo, 30 archivos máximos, Flatpak-aware.

---

## `src/utils/process_utils.py`

```python
def is_running_in_flatpak() -> bool
```
Comprueba existencia de `/.flatpak-info`.

```python
def get_flatpak_app_id() -> str | None
```
Lee el App ID del archivo `/.flatpak-info`.

```python
def host_prefix() -> list[str] | None
```
Retorna `["flatpak-spawn", "--host"]` si está disponible, o `None`.

```python
def host_command(cmd: list) -> list
```
Prefija el comando con `host_prefix()` si está en Flatpak.

```python
def open_path(path: str) -> None
```
Abre una ruta en el gestor de archivos del escritorio con fallbacks múltiples.

```python
def query_glxinfo(query: str, running_in_flatpak: bool, timeout: int, host_timeout: int) -> str
```
Ejecuta `glxinfo` y extrae la línea que contiene `query`. Retorna `"Unknown"` si falla.

---

## `src/utils/resource_path.py`

```python
def resource_path(relative_path: str) -> str
```
Resuelve una ruta relativa al directorio base de la aplicación. Compatible con:
- Modo desarrollo (desde la raíz del repositorio)
- Bundle PyInstaller (`sys._MEIPASS`)

---

## `src/utils/safe_archive.py`

```python
def safe_extractall(archive_path: str, dest_dir: str) -> None
```
Extrae un ZIP con protección contra path traversal (filtra rutas con `..`).

---

## `src/utils/voxel_icons.py`

Funciones que retornan `QIcon` generados con `QPainter`:

```python
make_gear_icon(hex_color: str, size: int = 24) -> QIcon
make_rocket_icon(hex_color: str, size: int = 24) -> QIcon
make_download_icon(hex_color: str, size: int = 24) -> QIcon
make_migration_icon(hex_color: str, size: int = 24) -> QIcon
make_folder_icon(hex_color: str, size: int = 24) -> QIcon
make_shield_icon(hex_color: str, size: int = 24) -> QIcon
make_search_icon(hex_color: str, size: int = 24) -> QIcon
# ... y más en el archivo
```

---

## `src/utils/colors.py`

```python
def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> tuple[int, int, int, int]
```
Convierte un color hexadecimal a tupla RGBA (0-255).

---

*Referencia de CianovaLauncher. Actualizar al agregar APIs públicas nuevas. Última revisión: 2026-12-27.*

---

## `src/core/version_ops.py` y demás módulos complementarios

### `src/core/install_ops.py`

```python
def detect_installation(app) -> str          # establece app.active_path según install_mode
def get_version_paths(app) -> dict           # rutas resueltas del modo activo
class SleekVersionCard(QWidget)              # tarjeta de versión con drag & drop (orden custom)
```
> Deuda técnica conocida (ADR pendiente de separar): este módulo de `core/` contiene un widget Qt completo.

### `src/core/worker.py`

```python
class LogicWorker(QThread):
    def __init__(self, task: Callable, *args)   # base genérica de background tasks
    # Signals: finished(result), error(exception_str)
```

### `src/core/ui_utils.py`

```python
class FlowLayout(QLayout)                    # wrap responsive (pills/indicadores de PlayTab)
class ResponsiveGridLayout(QLayout)          # grid de columnas uniformes
class CreeperWatermarkWidget(QWidget)        # watermark decorativo (38% opacity)
def clear_layout(layout) -> None             # vacía un QLayout de forma segura
```

### `src/core/values.py` / `src/core/config_keys.py` / `src/core/ui_strings.py`

Módulos **hoja** del grafo de imports (solo constantes, cero dependencias de proyecto). `values.py` define `MODE_BIN_*`, `MODE_INSTALL_*`, `STYLE_*`; `config_keys.py` todas las claves `CONFIG_KEY_*` y `LAUNCH_ACTION_*`; `ui_strings.py` los fallbacks `UI_*` usados cuando no hay JSON de idioma cargado.

### `src/core/dependencies.py`

```python
def show_dependencies(app) -> None           # abre DependenciesDialog (dependencies_dialog.py)
show_dep_results = alias retrocompatible
```

### `src/utils/dialogs.py`

```python
def ask_open_filename_native(title: str, filter: str = "") -> str | None
def ask_open_filenames_native(title: str, filter: str = "") -> list[str]
def ask_save_filename_native(title: str, default_path: str = "", filter: str = "") -> str | None
def ask_directory_native(title: str, start_path: str = "") -> str | None
```
Selectores nativos via **zenity** con fallback a `QFileDialog`. Retorna `None` al cancelarlo el usuario (`_ZenityCancelled` interno). Los títulos ya llegan traducidos (`c.t(...)` de cada cliente). Usado por `version_manager_dialog`, `migration_wizard`, `install_dialog`, `skin_pack_tool` y 6 tabs.
