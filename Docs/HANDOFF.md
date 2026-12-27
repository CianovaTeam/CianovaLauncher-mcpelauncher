# 📋 HANDOFF — Estado de preparación para el próximo desarrollo

> **Propósito:** este documento es el punto de partida de la PRÓXIMA tanda de desarrollo.
> Captura el snapshot del proyecto al 2026-12-27 y reserva el espacio para la instrucción del desarrollo a definir.
> Para contexto general de agentes ver primero [`../AGENTS.md`](../AGENTS.md).

---

## 1. Snapshot del proyecto

| Aspecto | Valor |
|---------|-------|
| Versión estable | 3.2 (`mainqt6`) |
| Versión en curso | **4.0.0 `[Sin publicar]`** en `feature/logs-tab` |
| Rama de trabajo | `feature/logs-tab` publicada en `origin` — versionado por tag incluido |
| Working tree | Limpio; suite de tests en verde (pytest con Qt offscreen) |
| Features principales de la rama | Pestaña Logs renovada, paneles laterales colapsables en Jugar, carrusel de noticias (`cianova-news`, ADR-0009), hotfixes, autoactualización Portable/AppImage, AppImage, marca de agua configurable y mejoras de rendimiento/UI |
| Pendiente antes de release | Ver checklist de cierre en la sección 6 |

## 2. Documentación (fuente de verdad)

| Doc | Estado |
|-----|--------|
| [`../AGENTS.md`](../AGENTS.md) | ✅ Revisado 2026-12-27 — onboarding, reglas R1–R8, mapas de módulos y flujos |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | ✅ Actualizada (Logs, Play/paneles, hotfix, noticias, permisos Flatpak, packaging) |
| [`USAGE.md`](USAGE.md) | ✅ Actualizada (run.sh, args, builds, tests y catálogo de tests) |
| [`API_REFERENCE.md`](API_REFERENCE.md) | ✅ Actualizada (complementos: install_ops, worker, ui_utils, values, dialogs) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | ✅ Convenio ADR + checklist release/hotfix |
| [`adr/`](adr/README.md) | ✅ 9 ADRs (0001–0009) instaurando el convenio de decisiones |
| [`MANUAL DE USO.md`](MANUAL%20DE%20USO.md) | ✅ Actualizado (instalación, paneles laterales, marca de agua y solución de problemas) |
| [`Docs/AGENTS.md`](AGENTS.md) | ✅ Navegación extendida (Logs, hotfix, noticias, dialogs) |
| [`Changelog.md`](Changelog.md) | ✅ Sección 4.0.0 reescrita para usuarios |

## 3. Deuda técnica / limpieza (candidatos para la próxima sesión)

1. **`src/utils/dialogs.py::_run_zenity`** — `print()` que viola R6 (~línea 36). Cambiar a `logger.debug`. *(2 min)*
2. **`run.sh`** — exporta `CIANOVA_DEBUG=1`, variable ya muerta en el código. Quitar o re-implementar. *(2 min)*
3. **`build-flatpak.sh`** — pasos impresos desalineados (dice `[x/6]` y termina `[5/5]`). *Cosmético.*
4. **`.github/workflows/release.yml`** — comentario de cabecera dice "jobs en paralelo" pero `appimage` tiene `needs: release`. *Cosmético.*
5. **`VERSION_MANIFEST_URL`** en `constants.py` aún apunta a `PlaGaPlusDev/mcpelauncher-versiondb` — si se finaliza la migración a CianovaTeam, verificar/reempazar. *(verificar con owner)*
6. **`install_ops.py::SleekVersionCard`** — widget Qt completo en `core/` (ADR pendiente de separar capa). Refactor mayor.
7. **`settings_tab.py` (~140 KB)** — sigue siendo el archivo más grande; `settings_controls.py`/`settings_cards.py`, `install_*_widgets.py` y `play_*` ya están separados. Candidato a seguir dividiendo. *(sesión dedicada)*
8. **Type hints** — ausentes en código heredado; exigir en código nuevo (ya está en CONTRIBUTING).

## 4. Riesgos conocidos / gotchas para el desarrollo entrante

- **Imports circulares:** tocar `values.py`/`config_keys.py`/`ui_strings.py` = hojas, nunca importen del proyecto (ADR-0003 / regla R2).
- **Config en threads:** siempre `app.config_manager.set/get` (RLock + debounce 400ms). R3.
- **UI desde threads:** solo `QTimer.singleShot(0, ...)` o signals. R4.
- **Flatpak:** toda lectura de rutas/placeholders pasa por `process_utils` (`is_running_in_flatpak`, `host_prefix`). R5.
- **i18n:** strings nuevos = 7 archivos JSON (+ fallback `ui_strings.py`), uso `c.t()`. R7.
- **Modo de branches NO contiguos:** `main`, `mainqt5`, `mainqt6`, `feature/logs-tab` y `gh-pages` viven en el mismo repo pero **el deploy de gh-pages se hace únicamente desde el workflow** y el versionado web vive en CianovaLaunREPO — no pushear manualmente nada de gh-pages desde `mainqt*`.

## 5. Próximo desarrollo (RESERVA)

> **Esta sección está reservada para la instrucción del próximo desarrollo que se definirá a continuación.**

```
### Objetivo
    (por definir)

### Alcance / criterios de aceptación
    (por definir)

### Módulos estimados a tocar
    (por definir)

### Plan de tarea
    (por definir)
```

### ✅ IMPLEMENTADO (2026-11-21): repositorio de noticias para el carrusel

Ver **ADR-0009**. El plan original (feed plano `news.json` + banners) evolucionó a
un repositorio estático con índice + documentos Markdown.

**Repositorio `CianovaTeam/cianova-news`** (público, Pages + espejo jsDelivr):
```
cianova-news/
├── news.json                 ← índice (schema 1, items con title/summary por idioma)
├── news/<id>.md              ← cuerpo completo con front matter JSON
├── scripts/                  ← scrape_minecraft.py, add_cianova_news.py, sync_releases.py, build_index.py
├── .github/workflows/        ← scrape.yml, add-news.yml, sync-releases.yml, validate.yml
└── .nojekyll                 ← sirve los .md en crudo
```

**Contenido sembrado:** 8 noticias Bedrock (26.60 → 1.21.130) + `cianova-v4.0.0`.
Fuente Minecraft: `launchercontent.mojang.com/v2/bedrockPatchNotes.json` (cuerpo) +
intro de `es.minecraft.wiki` (CC BY-NC-SA 3.0, con atribución).

**En el launcher:**
- `src/core/news_service.py` (Qt-free) + `news_workers.py` (QThreads).
- `src/utils/remote_json.py` extraído y reutilizado (Pages → jsDelivr → caché).
- `src/gui/news_feed_dialog.py` (lista + detalle Markdown).
- `NewsCarouselCard` data-driven con imágenes async, badge, dots y clic al feed.
- Filtro en Ajustes → General (`news_filter`: none|minecraft|cianova|both; default both).
- Caché `~/.cache/mcpelauncher/news/`; refresco del índice cada 6 h; nunca bloquea el arranque.
- i18n en los 7 idiomas; tests `test_news_service.py`, `test_news_carousel.py`, `test_settings_news.py`.

**Verificado:** Pages `news.json` y `news/*.md` → HTTP 200; jsDelivr OK; smoke offscreen
del launcher OK; suite de tests en verde con Qt offscreen.

## 6. Checklist de cierre post-desarrollo

- [ ] Tests en verde: `QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q`
- [ ] `Docs/Changelog.md` actualizado (Keep a Changelog, version correcta)
- [ ] ADR nuevo si la decisión es significativa (ver convenio en `CONTRIBUTING.md`)
- [ ] Mapas de módulos actualizados en `AGENTS.md` si hay módulos nuevos
- [ ] Flags y secretos de release revisados si toca publicar

### Cierre de rama (versión 4.0.0)

- [ ] Abrir PR de `feature/logs-tab` (ya subida a `origin`) contra `mainqt6`
- [ ] Tag anotado `v4.0.0` sobre el merge en `mainqt6` y `git push origin v4.0.0` — el tag es la fuente de verdad (ADR-0008); **no** se edita `VERSION_LAUNCHER`
- [ ] Verificar que `Docs/Changelog.md` tiene la sección `## [4.0.0]` (el workflow falla si no existe o está vacía)
- [ ] `version.json` (gh-pages + `flatpak-app`) solo cuando la release esté publicada
- [ ] Borrar `feature/logs-tab` tras el merge (rama de larga vida ya cumplió su ciclo)
