# 📋 HANDOFF — Estado de preparación para el próximo desarrollo

> **Propósito:** este documento es el punto de partida de la PRÓXIMA tanda de desarrollo.
> Captura el snapshot del proyecto al 2026-10-29 y reserva el espacio para la instrucción del desarrollo a definir.
> Para contexto general de agentes ver primero [`../AGENTS.md`](../AGENTS.md).

---

## 1. Snapshot del proyecto

| Aspecto | Valor |
|---------|-------|
| Versión estable | 3.2 (`mainqt6`) |
| Versión en curso | **4.0.0 `[Sin publicar]`** en `feature/logs-tab` |
| HEAD al cierre | `feature/logs-tab` (rama local, **sin push**) — versionado por tag incluido |
| Working tree | Limpio (tests 274 en verde) |
| Su principal feature de la rama | Logs tab rediseñada (chunks + combo + indicadores), overhaul UI/i18n/perf (sep), hotfix system, dominio `cianovalauncher.org` (CianovaTeam) |
| Pendiente antes de release | Ver checklist de cierre en la sección 6 |

## 2. Documentación (fuente de verdad)

| Doc | Estado |
|-----|--------|
| [`../AGENTS.md`](../AGENTS.md) | ✅ Verificado 2026-10-29 contra HEAD — onboarding, reglas R1–R8, flujos |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | ✅ Actualizada (Logs tab, hotfix, permisos Flatpak, utils/dialogs) |
| [`USAGE.md`](USAGE.md) | ✅ Actualizada (run.sh, args, tests, dialogs) |
| [`API_REFERENCE.md`](API_REFERENCE.md) | ✅ Actualizada (complementos: install_ops, worker, ui_utils, values, dialogs) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | ✅ Convenio ADR + checklist release/hotfix |
| [`adr/`](adr/README.md) | ✅ 8 ADRs (0001–0008) instaurando el convenio de decisiones |
| `MANUAL DE USO.md` | ✅ Cabecera a 3.2/4.0.0 — contenido usuario aún con la Logs tab sin detallar |
| `Docs/AGENTS.md` | ✅ Navegación extendida (Logs, hotfix, dialogs) |

## 3. Deuda técnica / limpieza (candidatos para la próxima sesión)

1. **`src/utils/dialogs.py::_run_zenity`** — `print()` que viola R6 (~línea 36). Cambiar a `logger.debug`. *(2 min)*
2. **`run.sh`** — exporta `CIANOVA_DEBUG=1`, variable ya muerta en el código. Quitar o re-implementar. *(2 min)*
3. **`build-flatpak.sh`** — pasos impresos desalineados (dice `[x/6]` y termina `[5/5]`). *Cosmético.*
4. **`.github/workflows/release.yml`** — comentario de cabecera dice "jobs en paralelo" pero `appimage` tiene `needs: release`. *Cosmético.*
5. **`VERSION_MANIFEST_URL`** en `constants.py` aún apunta a `PlaGaPlusDev/mcpelauncher-versiondb` — si se finaliza la migración a CianovaTeam, verificar/reempazar. *(verificar con owner)*
6. **`install_ops.py::SleekVersionCard`** — widget Qt completo en `core/` (ADR pendiente de separar capa). Refactor mayor.
7. **`settings_tab.py` 229 KB / `install_dialog.py` 128 KB** — candidatos a split por secciones. *(sesión dedicada)*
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

### PLAN (borrador, sin implementar): repositorio de noticias para el carrusel

Estado: **solo plan** (2026-11-01). Reemplazar los items hardcodeados de
`NewsCarouselCard._get_items()` (play_tab.py) por un feed remoto gestionado
en su propio repositorio.

Repositorio nuevo (p.ej. `CianovaTeam/launcher-news`, branch `main` servido
vía GitHub Pages o raw):
```
launcher-news/
├── news.json                  ← feed (último primeiro, límite ~10 items)
└── banners/<id>.png|.jpg      ← imágenes referenciadas por URL absoluta
```
Schema de cada item:
```json
{
  "id": "spring-to-life",
  "title": "texto corto (título)",
  "desc": "texto largo breve (descripción, ~2 líneas)",
  "image": "https://.../banners/spring.jpg",   // opcional; si falta → placeholder
  "link": "https://..."                        // opcional (clic banner/título)
}
```
Workflows del repo del feed:
- `publish.yml`: workflow_dispatch o push a `news.json`/banners → valida schema
  (título corto, imagen 16:5 aprox., tamaño < X MB) y despliega a Pages
- opcional: "borrador" branch → PR review antes de publicar

Consumo en el launcher:
- `play_tab.NewsCarouselCard` fetch con `QNetworkAccessManager` (no bloquear UI);
  fallback offline → items hardcodeados actuales (compatibilidad)
- URL base del feed en `constants.py` (similar a `UPDATE_CHECK_URL`)
- sin caché agresiva; respetar `UPDATE_CHECK_INTERVAL`-style throttle

Criterios de aceptación (cuando se implemente):
- carrusel muestra noticias del feed, con título/desc/imagen por item y dots N
- sin red: muestra fallback local sin crash
- feed invalido/retardo → no bloquea el arranque del launcher
```

> **Nota:** el bloque PLAN se elimina cuando este desarrollo entre en ejecución
> (se moverá a su propia sección activa).

## 6. Checklist de cierre post-desarrollo

- [ ] Tests en verde: `python -m pytest tests/ -v`
- [ ] `Docs/Changelog.md` actualizado (Keep a Changelog, version correcta)
- [ ] ADR nuevo si la decisión es significativa (ver convenio en `CONTRIBUTING.md`)
- [ ] Mapas de módulos actualizados en `AGENTS.md` si hay módulos nuevos
- [ ] `VERSION_LAUNCHER` + release flags listos si toca publicar

### Cierre de rama (versión 4.0.0)

- [ ] Subir `feature/logs-tab` y abrir PR contra `mainqt6` (39 commits, revisión ya hecha)
- [ ] Tag anotado `v4.0.0` sobre el merge en `mainqt6` y `git push origin v4.0.0` — el tag es la fuente de verdad (ADR-0008); **no** se edita `VERSION_LAUNCHER`
- [ ] Verificar que `Docs/Changelog.md` tiene la sección `## [4.0.0]` (el workflow falla si no existe o está vacía)
- [ ] `version.json` (gh-pages + `flatpak-app`) solo cuando la release esté publicada
- [ ] Borrar `feature/logs-tab` tras el merge (rama de larga vida ya cumplió su ciclo)
