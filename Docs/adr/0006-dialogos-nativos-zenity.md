# ADR-0006: Diálogos nativos de archivos vía zenity con fallback QFileDialog

## Estado
Accepted

## Fecha
2026-10-29 (retro-documentado desde el overhaul de la rama `feature/logs-tab`; módulo `src/utils/dialogs.py`).

## Contexto
Los selectores de `QFileDialog` (Qt plugin nativo) funcionan bien fuera de sandbox, pero dentro del Flatpak:
1. El theming del diálogo Qt no respeta el tema GTK del host (parece "extraño" en GNOME/Mint).
2. Los navegadores Qt dentro del sandbox requieren paths portalizados; algunos hosts estrictos (con `flatpak-spawn` sin acceso correcto a XDG_PORTALS) los bloquean.

## Decisión
Módulo `src/utils/dialogs.py` con API unificada (`ask_open_filename_native`, `ask_open_filenames_native`, `ask_save_filename_native`, `ask_directory_native`):
1. Intenta **zenity** (GTK dialogs nativas del host, disponibles en la gran mayoría de distros).
2. Si zenity no existe o falla (incluida cancelación del usuario → `_ZenityCancelled`), cae a **QFileDialog** nativo (portal).
3. Si tampoco está disponible el fallback QT, usa el selector no-nativo de Qt.

Todos los títulos se pasan ya traducidos por el llamador (`c.t("UI_OPEN_FILE_TITLE")`, etc.).

## Alternativas consideradas
### Solo QFileDialog
- Pros: una sola API.
- Contras: los problemas de theming/portal 1 y 2 anteriores. **Rechazada.**

### Solo zenity
- Pros: theming perfecto en host.
- Contras: rotura total en distros sin zenity (rango inaceptable). **Rechazada.**

### GTK dialogs via dbus portal (org.freedesktop.portal.FileChooser) directo
- Pros: técnicamente la mejor solución.
- Contras: requiere hablar D-Bus con mime filters manualmente — más complejidad que dos líneas de subprocess. Zenity ya hace exactamente esto bajo el capó. **Rechazada por ahora** (a revisar si se requiere más granularidad de filtros).

## Consecuencias
- Consumidores actuales: `version_manager_dialog`, `migration_wizard`, `install_dialog`, `skin_pack_tool` y los tabs worlds/packs/mods/screenshots/logs/settings.
- **Deuda conocida:** `_run_zenity()` tiene un `print()` (línea ~36) que viola la regla R6 — corregir con `logger.debug` en el siguiente touch del archivo.
- Los llamadores deben manejar `None` (cancelado) — la mayoría ya lo hace.
