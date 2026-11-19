# ADR-0005: Hotfixes críticos vía campo `hotfix` en `version.json`

## Estado
Accepted

## Fecha
Retro-documentado (2026-10-29). Decisión original: v3.2 (2026-08).

## Contexto
El update checker estándar (comparación de `latest_version` en `version.json` cada 24h) es demasiado lento/inflexible para casos críticos: un bug que corrompe datos, un binario upstream roto, o una migración de URLs. Ningún mecanismo para **avisar a los usuarios ya instalados** inmediatamente.

## Decisión
Publicar en `version.json` (gh-pages) un campo opcional:
```json
"hotfix": { "id": "hf-<sha1[12]>", "title": "...", "body": "...", "force": false }
```
- El workflow `release.yml` recibe inputs `is_hotfix`, `hotfix_reason`, `hotfix_force` y escribe el bloque al actualizar `version.json`.
- `UpdateChecker` (async, `QNetworkAccessManager`) parsea el campo y muestra el aviso; `force: true` lo hace bloqueante frente al flujo normal de la app.
- El `id` permite deduplicar el aviso en el cliente (no re-mostrar un hotfix ya visto).

## Alternativas consideradas
### Bump de `latest_version` sin hotfix
- Pros: cero código nuevo.
- Contras: el usuario ve solo "hay actualización"; no transmite gravedad ni contexto; los usuarios stale tardan 24h. **Rechazada.**

### Notificaciones push (FDN, webhook)
- Pros: inmediatez.
- Contras: infraestructura extra + dependencia de servicios de terceros para un launcher flatpak de nicho. **Rechazada.**

### GPG-signed update feed
- Pros: integridad fuerte.
- Contras: complejidad de verificación en Python; la descarga de binarios/updates ya pasa por HTTPS a GitHub infraestructuras propias. Se revisará si algún día se sirve el feed de servidores propios. 

## Consecuencias
- `UPDATE_CHECK_URL` y `UPDATE_CHECK_INTERVAL` viven en `constants.py`.
- El checkpoint del aviso no es persistente: si la config incluye `last_hotfix_shown`, se respeta para no spamear (ver `update_checker.py` — el `id` campaña dedup).
- Procedimiento de release documentado en `Docs/CONTRIBUTING.md` (sección Release y hotfix).

### Actualización 2026-11-19
- `UPDATE_CHECK_INTERVAL` baja a **6 h** y `main_window` repite la comprobación cada 30 min mientras la app está abierta (el intervalo real sigue siendo 6 h).
- El aviso es accionable: *Actualizar* abre `UPDATE_PAGE_URL` (`https://cianovalauncher.org/`). Un hotfix `force` solo ofrece ese botón (no se puede ignorar).
- El `id` ignorado se persiste en `CONFIG_KEY_UPDATE_IGNORE_HOTFIX` (`update_ignore_hotfix_id`), no en `last_hotfix_shown`.
- `version.json` se escribe en el job `publish`, que depende de `release` y `appimage` (ADR-0008 para el versionado por tag).
- Un hotfix de la misma versión se lanza con `workflow_dispatch` (`version` = tag ya publicado + `is_hotfix=true`), no empujando el tag otra vez.
