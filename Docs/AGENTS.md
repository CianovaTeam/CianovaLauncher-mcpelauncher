# 🤖 AGENTS.md — CianovaLauncher (Docs/)

> Esta es la **guía extendida para agentes IA** que trabajen en el repositorio.  
> El `AGENTS.md` de la raíz tiene el resumen ejecutivo. Este documento añade contexto adicional.

---

## Estado del proyecto

| Aspecto | Estado |
|---------|--------|
| Versión estable | **3.2** ("UI Update") — constante `VERSION_LAUNCHER` |
| Versión en desarrollo | **4.0.0** (`[Sin publicar]` en Changelog) |
| Rama de trabajo | `feature/logs-tab` (UI/i18n/rendimiento, Logs, noticias y paneles colapsables). Estable: `mainqt6` |
| Python mínimo | 3.10 |
| UI Framework | PySide6 (Qt6) |
| Packaging | Flatpak + portable PyInstaller + AppImage |
| Tests | pytest, 39 módulos de test (`test_*.py`) + `conftest.py` |
| Idiomas | 7 (en, es, fr, it, pt, ca, de) |
| Plataforma | Linux únicamente |

---

## Contexto del proyecto

CianovaLauncher es el front-end GUI del ecosistema **mcpelauncher-manifest** (motor de emulación de Minecraft Bedrock para Linux). La app NO incluye el juego; actúa como orquestador que:
1. Gestiona versiones descargadas (APK o Google Play)
2. Configura el entorno de lanzamiento (GPU, mods, env vars)
3. Lanza el motor `mcpelauncher-client` con los parámetros correctos

**Equipos/créditos:**
- UI y launcher: `@PlaGaPlusDev`, `@Leimsoto`, `@DarkAnubis0100`
- Motor mcpelauncher: ChristopherHX, MCMrARM y equipo
- Sitio web: [cianovalauncher.org](https://cianovalauncher.org)

---

## Guía de navegación para agentes

### "¿Cómo funciona el sistema de traducción?"
→ Ver `src/core/language_manager.py` + `src/langs/*.json`  
→ La función `c.t(key)` en `constants.py` es el entry point

### "¿Cómo se gestiona la configuración?"
→ `src/core/config_manager.py` (`ConfigManager`)  
→ Claves en `src/core/config_keys.py`  
→ Valores por defecto en `ConfigManager.__init__::default_config`

### "¿Cómo se detecta si estamos en Flatpak?"
→ `src/utils/process_utils.py::is_running_in_flatpak()`  
→ Comprueba existencia de `/.flatpak-info`

### "¿Cómo se lanza el juego?"
→ `src/core/app_logic.py::launch_game(app)`  
→ Flujo: obtener versión → mods → construir cmd → env vars → subprocess

### "¿Cómo funciona la pestaña Logs?"
→ `src/gui/tabs/logs_tab.py` (5º tab registrado en `main_window.py`)  
→ Lectura incremental por chunks + combo por timestamp; indicador de sesión activa (verde) vs. histórica (gris)  
→ Tests: `tests/test_logs_tab.py` (QApplication offscreen)

### "¿Cómo funciona el sistema de hotfix?"
→ `src/core/update_checker.py` (parsea campo `hotfix` del `version.json` con `id/title/body/force`)  
→ Publish: inputs `is_hotfix`, `hotfix_reason`, `hotfix_force` del workflow `release.yml`  
→ [ADR-0005](adr/0005-hotfix-via-version-json.md)

### "¿Cómo funciona el carrusel de noticias?"
→ `src/gui/tabs/play_tab.py::NewsCarouselCard` (data-driven) + `src/gui/news_feed_dialog.py`
→ `src/core/news_service.py` (índice/filtros/caché) + `src/core/news_workers.py` (QThreads)
→ Contenido en el repo `CianovaTeam/cianova-news` (ADR-0009); filtro `news_filter` en Ajustes

### "¿Cómo pido archivos al usuario (APK, carpeta)?"
→ `src/utils/dialogs.py` (`ask_open_filename_native`, `ask_directory_native`, ...)  
→ zenity nativo con fallback `QFileDialog`

### "¿Cómo se instala una versión nueva?"
→ `src/gui/install_dialog.py` (UI)  
→ `src/core/google_integration.py` (si es de Google Play)  
→ `src/core/version_ops.py` (gestión del directorio)

### "¿Cómo añado una opción nueva en Ajustes?"
→ `src/core/config_keys.py` (nueva clave)  
→ `src/core/config_manager.py::default_config` (valor default)  
→ `src/gui/tabs/settings_tab.py` (widget en la UI)  
→ `src/langs/*.json` (traducción × 7 archivos)

### "¿Cómo funcionan los perfiles?"
→ `src/core/profiles.py`  
→ Sistema de symlinks: `games/ → profiles/{name}/games/`

### "¿Dónde están los iconos de la UI?"
→ Iconos vectoriales: `src/utils/voxel_icons.py` (generados con QPainter)  
→ Iconos de versiones: `src/utils/image_manager.py`

### "¿Cómo se construye el Flatpak?"
→ `build-flatpak.sh` (script de build)  
→ `org.cianova.Launcher.yml` (manifiesto Flatpak)  
→ Ver [USAGE.md](USAGE.md#32-build-flatpak) para paso a paso

---

## Patrones comunes en el código

### Patrón: Acceso al `app` object
La mayoría de funciones de core reciben `app` (instancia de `CianovaLauncherApp`) como primer argumento. Esto es equivalente a pasar el contexto global de la aplicación.

```python
# Atributos importantes del app object:
app.active_path      # str: ruta base de datos (~/.local/share/mcpelauncher/)
app.config           # dict: configuración activa
app.config_manager   # ConfigManager: para get/set con persistencia
app.home             # str: os.path.expanduser("~")
app.running_in_flatpak  # bool
app.profiles_supported  # bool
app.our_data_path    # str: ruta del sandbox Flatpak (si aplica)
```

### Patrón: Worker threads
Para operaciones lentas (descargas, instalaciones):

```python
class MiWorker(QThread):
    progress = Signal(int)      # 0-100
    status = Signal(str)        # mensaje para el usuario
    finished = Signal(bool, str) # (éxito, mensaje)
    
    def run(self):
        try:
            # operación lenta...
            self.progress.emit(50)
            self.status.emit(c.t("UI_PROGRESO"))
            self.finished.emit(True, "")
        except Exception as e:
            self.finished.emit(False, str(e))
```

### Patrón: Diálogos custom
Usar siempre `src/gui/custom_dialogs.py` en lugar de `QMessageBox` directamente:

```python
from src.gui import custom_dialogs as messagebox

messagebox.showinfo(parent, título, mensaje)
messagebox.showerror(parent, título, mensaje)
messagebox.showwarning(parent, título, mensaje)
ok = messagebox.askyesno(parent, título, pregunta)  # bool
```

### Patrón: Rutas de datos Flatpak-aware
```python
from src.utils.process_utils import is_running_in_flatpak, get_flatpak_app_id

if is_running_in_flatpak():
    fid = get_flatpak_app_id() or c.DEFAULT_FLATPAK_ID
    data_path = os.path.join(home, c.FLATPAK_DATA_DIR, fid, "data", "mcpelauncher")
else:
    data_path = os.path.join(home, c.LOCAL_SHARE_DIR)
```

---

## Áreas de deuda técnica conocidas

1. **`settings_tab.py`** (~140 KB) sigue siendo el archivo más grande del proyecto; los controles y tarjetas ya están separados en `settings_controls.py` y `settings_cards.py`. Candidato a seguir dividiendo por secciones.
2. **`install_dialog.py`** y **`play_tab.py`** ya están divididos en submódulos (`install_*_widgets.py`, `play_cards.py`, `play_sidebar_widgets.py`); mantén los imports originales re-exportados.
3. **`install_ops.py::SleekVersionCard`** es un widget Qt dentro de `core/` (capa pendiente de separar).
4. **Tests de GUI:** la cobertura creció (Logs, Play, noticias, diálogos, paquetes), pero sigue siendo menor que la de `core/`.
5. **Type hints:** no están presentes en la mayoría del código heredado. Las funciones nuevas deben incluirlos.

---

## Decisiones de diseño documentadas

### ¿Por qué `constants.py` re-exporta desde sub-módulos?
Para evitar imports circulares. `values.py` y `config_keys.py` son hojas del grafo de dependencias (no importan nada del proyecto). `constants.py` los re-exporta al final del archivo con `from .core.values import *`.

### ¿Por qué usar symlinks para perfiles?
El motor `mcpelauncher-client` espera los datos en una ruta fija (`games/com.mojang/`). Los symlinks permiten swapear el directorio activo sin modificar el motor.

### ¿Por qué hay `ui_strings.py` si existen archivos JSON de traducción?
`ui_strings.py` contiene las strings de UI como constantes Python, funcionando como fallback cuando no hay archivo de idioma disponible (ej. en tests o instalaciones corruptas). El módulo `language_manager` sobreescribe `c.t` al cargar el idioma.

### ¿Por qué `voxel_icons.py` genera iconos en runtime?
Para que los iconos adapten su color al tema activo del usuario (12 temas de color). Los iconos SVG/PNG estáticos no permiten colorización dinámica fácilmente en Qt.

### ¿Por qué el debounce de 400ms en ConfigManager?
Para evitar escrituras frecuentes al disco cuando el usuario mueve sliders o cambia opciones rápidamente (ej. ajuste de escala de UI). El debounce agrupa múltiples cambios en una sola escritura.

---

## Documentos de referencia

| Documento | Contenido |
|-----------|-----------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Diagrama de capas, módulos, modos |
| [USAGE.md](USAGE.md) | Setup dev, builds, tests, debug |
| [API_REFERENCE.md](API_REFERENCE.md) | Firmas de funciones y clases clave |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Convenciones, workflow, checklist |
| [Changelog.md](Changelog.md) | Historial completo de cambios |
| [MANUAL DE USO.md](MANUAL%20DE%20USO.md) | Manual para usuarios finales |

---

*Guía para agentes — CianovaLauncher. Última revisión: 2026-12-27.*
