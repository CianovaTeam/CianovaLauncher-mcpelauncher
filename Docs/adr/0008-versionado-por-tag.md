# ADR-0008: Versionado por tag con `build_info` estampado en build

## Estado
Accepted

## Fecha
2026-11-19

## Contexto
Antes de esta decisión la versión de una release vivía en **cuatro sitios editables a mano**:

1. `VERSION_LAUNCHER` en `src/constants.py`.
2. `UPDATE_NAME` en `src/constants.py` (título que se muestra en el changelog de actualización).
3. El input `version` del workflow `release.yml` (con un default viejo, `v3.1.0`).
4. La cabecera de la sección correspondiente en `Docs/Changelog.md`.

Nada garantizaba que coincidieran. Un despiste típico (bump de `constants.py` olvidado, o tag distinto del input) producía un binario que se anunciaba como `3.2` mientras la release publicada era `4.0.0`. Además, el paso que extraía el changelog recortaba el patch (`4.0.0` → `4.0`) y buscaba un heading `# [4.0]`, por lo que el *body* de la release salía vacío.

Restricción adicional: el comparador de actualizaciones (`main_window.check_version_update`) hace `tuple(map(int, (v.split('.') + ['0','0'])[:3]))`, es decir, exige **exactamente tres componentes numéricos** (`X.Y.Z`).

## Decisión
El **tag git es la única fuente de verdad** de la versión, y CI la estampa en el binario antes de compilar.

1. **`src/build_info.py`** expone `VERSION`, `RELEASE_NAME`, `CHANNEL`, `COMMIT` y `BUILD_DATE`. Intenta importar `src/_build_info_generated.py`; si no existe (checkout limpio, desarrollo local) usa defaults `0.0.0-dev` / `dev`.
2. **`scripts/stamp_version.py`** genera `src/_build_info_generated.py`. Acepta `vX.Y.Z` o `X.Y.Z` y **rechaza cualquier otra forma** (protege el contrato de 3 componentes del update checker).
3. **`src/constants.py`** deriva `VERSION_LAUNCHER` de `build_info.VERSION` y `UPDATE_NAME` de `build_info.RELEASE_NAME` (con fallback `"UI Update"`). Ya no se editan a mano.
4. **`release.yml`**:
   - Se dispara con `push: tags: v*`; `workflow_dispatch` queda para ensayos/hotfix con `version` opcional (vacío ⇒ `github.ref_name`).
   - Un step *Resolve version* valida `X.Y.Z`, define `VERSION` (con `v`) y `RELEASE_TITLE`, y **falla** si no hay versión.
   - Un step *Stamp version into build* corre en **ambos** jobs (release y appimage) antes de PyInstaller.
   - *Extract changelog section* busca la sección exacta `## [X.Y.Z]`, la recorta y **falla si queda vacía**.
5. `src/_build_info_generated.py` está en `.gitignore`: es un artefacto de build, nunca se commitea.

Publicar una versión queda en:

```bash
git tag v4.0.0
git push origin v4.0.0
```

## Alternativas consideradas
### Inputs manuales en Actions + auto-bump semántico
- Pros: no requiere crear tags a mano; útil si se olvida el tag.
- Contras: sigue habiendo una fuente paralela (el input) que puede discrepar del tag y del binario; el auto-bump necesita leer el último tag y decidir major/minor/patch, lo que añade lógica y casos límite (tags de backup, prereleases). **Rechazada** como mecanismo principal.

### Escribir la versión en `constants.py` desde CI (sed/replace)
- Pros: un solo archivo de constantes, sin módulo nuevo.
- Contras: reescribir código fuente en CI ensucia el árbol y hace que el diff local no coincida con el compilado; cualquier fallo del `sed` deja la versión vieja silenciosamente. **Rechazada.**

### Mantener el status quo y solo documentar el bump manual
- Pros: cero cambios.
- Contras: no resuelve la desincronización ni el body vacío de la release; el fallo es silencioso (un binario con versión incorrecta solo se detecta al comparar). **Rechazada.**

## Consecuencias
- **Desarrollo local:** `VERSION_LAUNCHER` es `0.0.0-dev`. Es intencional; no rompe el update checker porque el tag solo se estampa en CI.
- **CI:** el `VERSION` del workflow siempre coincide con el tag publicado y con lo que reporta el binario.
- **Release:** si falta la sección del changelog o la versión no es `X.Y.Z`, el workflow falla antes de publicar (fail-fast).
- **Hotfix:** se mantiene el input `is_hotfix` + `hotfix_reason` (ver ADR-0005); el tag sigue mandando.
- **Deuda aceptada:** el `version` de `workflow_dispatch` permite publicar una versión que no exista como tag (GitHub creará el tag al publicar la release). Es el precio de poder ensayar/hotfixear sin crear el tag antes; el camino recomendado sigue siendo `push` del tag.
