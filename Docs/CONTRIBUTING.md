# 🤝 CONTRIBUTING.md — CianovaLauncher

> Guía de contribución para colaboradores y agentes IA.

---

## Convenciones de código

### Estilo general
- **Python 3.10+** con type hints recomendados en funciones nuevas.
- PEP 8 para formato. Líneas máximo 120 caracteres.
- Docstrings en inglés para funciones nuevas; comentarios en español/inglés son aceptables.
- `snake_case` para funciones y variables. `PascalCase` para clases. `UPPER_SNAKE_CASE` para constantes.

### Imports
Orden de imports en cada archivo:
```python
# 1. Stdlib
import os, sys, json

# 2. Qt
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import QTimer

# 3. Módulos del proyecto
from src import constants as c
from src.utils.logger import logger
from src.core.config_manager import ConfigManager
```

**Regla crítica:** No crear imports circulares. Ver [ARCHITECTURE.md](ARCHITECTURE.md#2-módulo-de-constantes-y-anti-circular-imports).

### Logging
```python
# ✅ Correcto
from src.utils.logger import logger
logger.info("Mensaje descriptivo")
logger.error(f"Error al hacer X: {e}")

# ❌ Incorrecto
print("Mensaje de debug")
```

### Strings de UI
```python
# ✅ Correcto — traducible
label.setText(c.t("UI_MI_CLAVE"))
button.setToolTip(c.t("UI_TOOLTIP_CLAVE"))

# ❌ Incorrecto — hardcoded
label.setText("Mi texto hardcoded")
```

### Config manager
```python
# ✅ Correcto — método set() con debounce y thread-safety
app.config_manager.set(c.CONFIG_KEY_MI_OPCION, valor)

# Para leer en cualquier momento:
valor = app.config_manager.get(c.CONFIG_KEY_MI_OPCION, default_value)

# ❌ Incorrecto — modificar el dict directamente
app.config["mi_opcion"] = valor  # No persiste con debounce
```

### Operaciones de UI desde threads
```python
# ✅ Correcto — usar singleShot para actualizar UI desde thread
def _mi_callback():
    label.setText("Actualizado")
QTimer.singleShot(0, _mi_callback)

# O mejor, usar signals Qt:
class MiWorker(QThread):
    resultado = Signal(str)
    def run(self):
        self.resultado.emit("valor")
```

---

## ADRs — Registro de decisiones (obligatorio para decisiones grandes)

Las decisiones arquitectónicas significativas se documentan como **ADRs** en `Docs/adr/` (formato MADR-lite: Status / Date / Context / Decision / Alternatives / Consequences, en español). Convención:

- Archivo: `000N-nombre-corto-en-kebab.md`. Numeración secuencial; nunca se reusa un número.
- **Escribir un ADR** cuando: se elige framework/dependencia mayor, se cambia el modelo de datos, se altera el flujo de lanzamiento o distribución, o se revierte una decisión anterior (nuevo ADR que Supersede al viejo).
- **No** se documenta trivia; lo obvio se comenta en código.

| ADR | Decisión | Estado |
|-----|----------|--------|
| [0001](adr/0001-orquestador-no-incluye-juego.md) | Launcher = orquestador; no distribuye el juego | Accepted |
| [0002](adr/0002-migracion-customtkinter-a-pyside6.md) | Migración de CustomTkinter a PySide6/Qt6 | Accepted |
| [0003](adr/0003-namespace-unico-de-constantes.md) | Namespace único `constants.py` contra imports circulares | Accepted |
| [0004](adr/0004-perfiles-con-symlinks.md) | Perfiles vía symlinks (`games/ → profiles/{name}/games/`) | Accepted |
| [0005](adr/0005-hotfix-via-version-json.md) | Hotfixes críticos vía campo `hotfix` en `version.json` | Accepted |
| [0006](adr/0006-dialogos-nativos-zenity.md) | Diálogos de archivos via zenity con fallback QFileDialog | Accepted |
| [0007](adr/0007-repositorio-flatpak-dedicado.md) | Repositorio Flatpak dedicado `CianovaTeam/flatpak-app` | Accepted |
| [0008](adr/0008-versionado-por-tag.md) | Versionado por tag con `build_info` estampado en build | Accepted |

> Nota: los ADR-0001–0004 son retro-documentados (decisiones tomadas antes de instaurar el convenio) y ofrecen el *porqué* de las reglas R1–R8 del `AGENTS.md` raíz.

---

## Release y hotfix

La versión sale **del tag** (`vX.Y.Z`), no de `constants.py` (ver [ADR-0008](adr/0008-versionado-por-tag.md)). El workflow `.github/workflows/release.yml` se dispara con `push` de un tag `v*` o con `workflow_dispatch` (inputs: `version`, `release_name`, `mcpelauncher_bins_version`, `is_hotfix`, `hotfix_reason`, `hotfix_force`, `dry_run`).

Cada release pasa primero por el job `validate` (suite completa + comprobación de la sección `## [X.Y.Z]` en `Docs/Changelog.md`); los builds no arrancan hasta que pasa (~1 min de gate). El workflow está serializado con `concurrency: { group: release }` para que dos tags no se pisen `version.json` ni `flatpak-app`. El job `publish` usa el environment `release`: para exigir aprobación humana, configura *required reviewers* en GitHub → Settings → Environments → `release`.

### Release normal

- [ ] `Docs/Changelog.md` tiene la sección `## [X.Y.Z]` (el workflow **falla** si no existe o está vacía)
- [ ] `git tag vX.Y.Z && git push origin vX.Y.Z`
- [ ] El workflow estampa la versión en el binario, compila `.flatpak`, `.tar.gz`, `.AppImage` y `.AppImage.zsync`
- [ ] El job `release` crea la release como **draft**; el job `appimage` la **publica** al subir el AppImage y su `.zsync` (si falla, queda en draft y `publish` no actualiza `version.json`)
- [ ] `version.json` (gh-pages + `CianovaTeam/flatpak-app`) se actualiza en el job `publish`, solo si `release` **y** `appimage` terminaron bien
- [ ] Secret `FLATPAK_APP_TOKEN` válido (push cross-repo al repo dedicado)
- [ ] El AppImage lleva embebida la update information de GitHub Releases (`gh-releases-zsync`) y el `.zsync` se publica como asset para GearLever/AppImageUpdate

### Hotfix urgente (misma versión, sin bump)

Un hotfix **re-publica una versión ya existente** para que los usuarios que ya la tienen reciban el aviso. El tag ya existe, así que no se empuja de nuevo: se lanza el workflow a mano.

1. Actions → *Release* → *Run workflow*.
2. `version`: la versión **ya publicada** (p. ej. `v4.0.0`).
3. `is_hotfix`: ✅ y `hotfix_reason`: descripción del problema crítico (obligatoria).
4. `hotfix_force`: ✅ solo si el usuario no debe poder ignorarlo.
5. Al terminar, `version.json` incluye `hotfix: { id, title, body, force }`; los clientes lo ven en la siguiente comprobación (cada 6 h o al arrancar). El botón **Actualizar** descarga y aplica el asset de la release en Portable/AppImage, o abre `https://cianovalauncher.org/` en Flatpak/dev. Los assets se sobrescriben en el mismo tag, por lo que el `version.json` no debe publicarse antes de que `appimage` termine.
6. Un release normal posterior borra automáticamente el bloque `hotfix`.

---

## Workflow de desarrollo

### Antes de hacer cambios
1. Lee `AGENTS.md` (raíz) y `Docs/ARCHITECTURE.md`.
2. Ejecuta los tests para asegurarte de que todo pasa: `QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q`.
3. Crea una branch: `git checkout -b feature/mi-funcionalidad`.

### Al añadir código nuevo
1. **Traducciones:** Añadir clave en los 7 archivos `src/langs/*.json`.
2. **Constantes:** Añadir a `config_keys.py`, `values.py` o `constants.py` según corresponda.
3. **Tests:** Escribir al menos un test en `tests/` para la nueva lógica de negocio.
4. **Docstring:** Documentar parámetros y retorno en funciones públicas.

### Al hacer commit
- Mensajes de commit descriptivos en presente: `Add hardware detection for ARM`, `Fix profile symlink on Wayland`.
- Un commit por cambio lógico.

### Pull Request
1. Asegúrate de que `QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q` pasa completamente (el workflow `ci.yml` lo revalida en Python 3.12 y 3.13).
2. Actualiza `Docs/Changelog.md` con la descripción del cambio.
3. Si añades módulos nuevos, actualiza el mapa en `AGENTS.md`.

---

## Añadir soporte para un nuevo idioma

1. Copia `src/langs/en.json` como base.
2. Nómbralo con el código ISO 639-1 (ej. `ja.json`).
3. Traduce todos los valores (no las claves).
4. Añade la entrada en `language_manager.py::get_available_languages()`:
   ```python
   "ja": "日本語",
   ```
5. Verifica con: `QT_QPA_PLATFORM=offscreen python -m pytest tests/test_language_manager.py -v`.

---

## Añadir un nuevo modo de binarios

1. Añade el valor en `src/core/values.py`:
   ```python
   MODE_BIN_MI_MODO = "mi_modo"
   ```
2. Maneja el nuevo modo en `app_logic.py` donde se construye el comando de lanzamiento.
3. Añade la opción en `gui/tabs/settings_tab.py` en el selector de modo de binarios.
4. Añade traducción en los 7 archivos JSON.

---

## Estructura de archivos de test

```python
# tests/test_mi_modulo.py
import pytest
from src.core.mi_modulo import mi_funcion

class TestMiFuncion:
    def test_caso_normal(self, tmp_config):
        cm, _ = tmp_config
        resultado = mi_funcion(argumento)
        assert resultado == valor_esperado
    
    def test_caso_error(self):
        with pytest.raises(ValueError):
            mi_funcion(argumento_invalido)
```

---

## Reglas para modificar la GUI

- **No** crear widgets de Qt en módulos de `core/` (excepto signals).
- Los tabs reciben `app` como `parent` y acceden a `app.config_manager`, `app.active_path`, etc.
- Usar el sistema de estilos QSS de `main_window.py` vía `app.setStyleSheet()`, no estilos inline.
- Los iconos se generan con `voxel_icons.py`. No usar imágenes PNG para iconos de UI.
- Los colores de acento se leen de `c.THEME_COLOR_MAP[app.config.get(c.CONFIG_KEY_COLOR_THEME)]`.

---

## Checklist antes de un PR

- [ ] `QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q` pasa sin errores
- [ ] Las cadenas de usuario tienen traducción en los 7 archivos JSON
- [ ] Las constantes nuevas están en `config_keys.py` o `values.py`
- [ ] No hay `print()` en código de producción
- [ ] No hay imports circulares
- [ ] Se actualiza `Docs/Changelog.md`
- [ ] Si se añade un módulo, se actualiza el mapa en `AGENTS.md`

---

*Guía de contribución de CianovaLauncher. Última revisión: 2026-12-27.*
