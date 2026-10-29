# ADR-0003: Namespace único de constantes (`constants.py`)

## Estado
Accepted

## Fecha
Retro-documentado (2026-10-29). Decisión original: v3.0 (2026-05).

## Contexto
Codificar strings de UI o claves de config directamente en módulos individuales produjo tres problemas reales:
1. **Imports circulares** — los módulos de `core/` se necesitan mutuamente; si cada módulo define sus constantes y depende de otros, el grafo se vuelve imposible de inicializar.
2. **Traducciones incompletas** — strings dispersos en 30+ módulos hacían inviable soportar 7 idiomas.
3. **Deriva de constantes** — el mismo valor duplicado divergía entre módulos al cambiar uno solo.

## Decisión
Un único namespace `src.constants` y tres módulos **hoja** (sin ninguna import de proyecto):
- `values.py` — `MODE_BIN_*`, `MODE_INSTALL_*`, `STYLE_*`
- `config_keys.py` — `CONFIG_KEY_*`, `LAUNCH_ACTION_*`
- `ui_strings.py` — fallbacks `UI_*` de strings de UI

`constants.py` re-exporta al final con `from .core.X import *` y registra `c.t(key, **kwargs)` como función de traducción (reemplazada en runtime por `language_manager` al cargar el JSON de idioma activo).

## Alternativas consideradas
### Constantes locales por módulo (status quo de v2)
- Pros: cero infraestructura.
- Contras: imports circulares reales que hubo que mover a mano; imposible de escalar i18n. **Rechazada.**

### Sistema de archivos de resource .qrc / .ts de Qt
- Pros: nativo de Qt (QTranslator).
- Contras: la app re-traduce en caliente al cambiar idioma (sin reinicio); el formato .ts es incómodo de mantener entre 7 idiomas por humanos. JSONs simples gana en diffs revisables. **Rechazada.**

### Supremacía de un singleton `Settings`
- Pros: relevante para POO.
- Contras: rondas de import a través de modules circulares mientras `constants` solo exporta datos puros. **Rechazada.**

## Consecuencias
- **R2 (regla crítica del AGENTS.md):** `values.py` y `config_keys.py` no pueden importar nada del proyecto — son hojas del grafo.
- Añadir una constante = editar `values.py`/`config_keys.py`, nunca el módulo cliente.
- Añadir una string de usuario = añadir la clave en los **7** `src/langs/*.json` + (opcional) fallback en `ui_strings.py`.
