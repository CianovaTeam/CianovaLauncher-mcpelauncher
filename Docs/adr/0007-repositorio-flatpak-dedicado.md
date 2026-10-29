# ADR-0007: Repositorio Flatpak dedicado (`CianovaTeam/flatpak-app`)

## Estado
Accepted

## Fecha
2026-10-29

## Contexto
Desde v3.x, el repositorio binario de Flatpak (`repo_dist/`, ~860 MB con deltas) y el
`version.json` de updates vivían **dentro de la rama `gh-pages` del repo del launcher**
(`CianovaTeam/CianovaLauncher-mcpelauncher`), la misma rama que:
- sirvió la web cianovalauncher.org,
- estaba sujeta a reglas de manejo especiales (no tocarla desde `mainqt*`,
  editar sintáxicamente vía clone local `CianovaLaunREPO`),
- sufría deploys mixtos: cada release pisaba website + repo binario en el mismo commit,
  con historial de git creciendo a cientos de MB por rollback imposible.

Esto mezclaba dos responsabilidades con ciclos de vida distintos (web ↔ blobs binarios),
hacía costoso el versionado y limpieza del repo flatpak, y generaba fricción para agentes
(rama sensible, doble cuidado).

## Decisión
Migrar el repositorio binario de Flatpak a su **propio repositorio** editable y servible:
`CianovaTeam/flatpak-app` (público), servido vía **GitHub Pages**:

| Artefacto | Ruta nueva |
|-----------|------------|
| Repo binario (app, deltas, summary) | `main:repo_dist/` → `https://cianovateam.github.io/flatpak-app/repo_dist` |
| Archivo de repo | `main:CianovaLauncher.flatpakrepo` (Url → URL anterior) |
| version.json | `main:version.json` → `https://cianovateam.github.io/flatpak-app/version.json` |
| Clave pública GPG | `main:public.gpg` |

Transición manteniendo compatibilidad:
- `gh-pages` **retiene una copia congelada** de `repo_dist` + `version.json:` los
  usuarios existentes cuyo remote apunta a `cianovalauncher.org/repo_dist` siguen
  recibiendo actualizaciones 3.1 hasta que reinstalen el remote.
- `release.yml` hace *dual-write* del `version.json` (gh-pages + flatpak-app).
- Los deploys de `repo_dist` **solo** pisarán `flatpak-app` (no la web).
- La web (ellaneous cianovalauncher.org) **sigue viviendo** en `gh-pages` del launcher.

## Alternativas consideradas
### Mantener todo en gh-pages (status quo)
- Pros: una sola pieza, un solo dominio.
- Contras: mezcla blobs 860MB con la web; make sense del repo se dispara; reglas confusas. **Rechazada.**

### Servir el repo binario via raw.githubusercontent.com
- Pros: sin configurar Pages.
- Contras: límites de rate sin caché CDN, menos robusto para un endpoint de installs. **Rechazada** (Pages igual CDN grátis).

### Añadir dominio propio `repo.cianovalauncher.org` apuntando a Pages
- Pros: branding consistente.
- Contras: requiere configurar DNS + CNAME en el org (acción del usuario no disponible en la migración). **Pospuesta** como mejora futura (documentada en HANDOFF).

## Consecuencias
- `UPDATE_CHECK_URL` (launcher) apunta a `https://cianovateam.github.io/flatpak-app/version.json`.
- README + `install.sh` de la web usan `https://cianovateam.github.io/flatpak-app/CianovaLauncher.flatpakrepo`.
- El workflow release usa el secret `FLATPAK_APP_TOKEN` para desplegar al repo dedicado
  (recomendado: rotarlo a un PAT de scope `actions/contents:write` del repo flatpak-app).
- El repo `flatpak-app` es la **única** fuente de verdad del repositorio binario de
  Flatpak para builds nuevos; su branch `main` = contenido publicado (Pages).
- El skill `cianova-launcher-mode` actualiza su tabla de repos: CianovaLaunREPO
  (clon local de gh-pages) queda como histórico/archive de la web, y el nuevo
  clone de trabajo recomendado es de `CianovaTeam/flatpak-app`.
