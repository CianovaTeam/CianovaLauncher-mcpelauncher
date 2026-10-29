# ADR-0002: Migración de CustomTkinter a PySide6 (Qt6)

## Estado
Accepted

## Fecha
Retro-documentado (2026-10-29). Decisión original: v3.0 (2026-05).

## Contexto
La v2 del launcher (rama `mainqt5`) usaba CustomTkinter sobre Tkinter, con binarios del motor compilados contra Qt5. Limitaciones observadas:
- Tkinter carece de natividad HiDPI, animaciones fluidas, theming QSS y widgets de lista/grid complejos.
- Repintado manual costoso para efectos "glass" y tarjetas.
- CustomTkinter es un proyecto comunitario pequeño sin garantía de mantenimiento.

## Decisión
Migrar toda la UI a **PySide6 (Qt6)** (rama `mainqt6`), eligiendo PySide6 sobre PyQt6 por ser la binding oficial sin restricciones adicionales (LGPL). El repo público mantiene la rama legacy `mainqt5` congelada.

## Alternativas consideradas
### Mantener CustomTkinter + refactor
- Pros: sin reescritura.
- Contras: techo de UX muy bajo; la UI ya alcanzaba el límite de custom-painting en Canvas. **Rechazada.**

### PyQt6 en vez de PySide6
- Pros: ecosistema similar.
- Contras: GPL explícita de binding (licenciamiento más restrictivo); PySide6 es oficial de Qt Company. **Rechazada.**

### GTK + PyGObject
- Pros: natividad máxima en GNOME.
- Contras: integración pobre fuera de GNOME y sin equipo con experiencia GTK en el proyecto. **Rechazada.**

## Consecuencias
- Ventana principal hereda `QMainWindow`; toda la UI usa QSS global generado en `apply_theme_settings()`.
- Los binarios utilizados son los de Qt6 de mcpelauncher-manifest (runtime KDE `org.kde.Platform//6.10` en Flatpak).
- Conviene revisar la ADR-0003 (constantes) al tocar código GUI: es el mayor consumidor de `c.t()`.

## Nota posterior (v3.0 → 4.0.0)
El overhaul de `feature/logs-tab` (sep) añadió animaciones tabulares (`AnimatedTabBar`/`AnimatedTabWidget`), i18n completo en runtime, lazy-loading y raster caching — ver `Docs/ARCHITECTURE.md` §10.
