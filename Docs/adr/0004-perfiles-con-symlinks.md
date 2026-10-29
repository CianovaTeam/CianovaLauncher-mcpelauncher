# ADR-0004: Perfiles vía symlinks (`games/ → profiles/{name}/games/`)

## Estado
Accepted

## Fecha
Retro-documentado (2026-10-29). Decisión original: v3.0 (2026-05).

## Contexto
 Los usuarios quieren configuraciones aisladas (mundos, packs, capturas, options.txt) sin duplicar versiones de MC (que pesan cientos de MB). El motor `mcpelauncher-client` busca los datos del juego en una ruta relativa fija dentro del data dir: `games/com.mojang/`.

## Decisión
El launcher reorganiza el data dir en `versions/` (compartidas) + `profiles/{name}/games/` (aislados por perfil) y crea un **symlink** `games → profiles/{perfil_activo}/games` que se re-apunta con `switch_profile()`. Si el sistema de archivos no soporta symlinks (FAT32, algunos NFS), `profiles_supported=False` y la UI oculta la feature (fallback sin perfiles).

## Alternativas consideradas
### Copiar `games/` completo por perfil
- Pros: funciona en cualquier FS.
- Contras: duplica mundos/packs (GBs por perfil); operaciones de switch lentas y propensas a corrupción si falla a mitad de copia. **Rechazada.**

### Parchear el motor para aceptar una ruta de datos
- Pros: solución "de raíz".
- Contras: obliga a mantener un fork del motor; viola la decisión ADR-0001 de consumir binarios de terceros tal cual. **Rechazada.**

### Bind mounts / namespaces
- Pros: sin symlink visible.
- Contras: requiere root o privileged helpers; inviabable en sandbox Flatpak. **Rechazada.**

## Consecuencias
- `profiles.py::ensure_profile_system` migra instalaciones antiguas (mueve `games/` real a `profiles/Default/games/` y coloca el symlink).
- El switch de perfil es `apply_profile_symlink` + update de config (`current_profile`) + refresh de todos los tabs que leen datos de `games/`.
- Los shortcuts de escritorio generados apuntan al binario con `-dg` del path activo; un cambio de perfil tras crear un shortcut mantiene el perfil con el que fue creado (recordar al documentar `version_ops.py::create_desktop_shortcut`).
