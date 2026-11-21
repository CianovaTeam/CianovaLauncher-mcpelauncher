# ADRs — Architecture Decision Records

Este directorio registra las **decisiones arquitectónicas significativas** del proyecto
(no el *qué* hizo el código, sino el *por qué* se hizo así y qué alternativas se descartaron).

## Formato (MADR-lite, en español)

```markdown
# ADR-000N: <título>

## Estado
Accepted | Proposed | Superseded por ADR-000M | Deprecated

## Fecha
YYYY-MM-DD

## Contexto
El problema/constraints que obligaron a decidir.

## Decisión
Qué se decidió y a qué alto nivel.

## Alternativas consideradas
### <alternativa>
- Pros / Contras / Razón del rechazo

## Consecuencias
Cómo afecta esto al desarrollo posterior y los trade-offs aceptados.
```

## Convención

- **Numeración:** `000N-nombre-en-kebab-case.md`, secuencial, **nunca se reusa un número**.
- **Lifecycle:** `Proposed → Accepted → (Superseded | Deprecated)`. Los ADRs viejos **no se borran**: capturan contexto histórico.
- **Escribir un ADR** cuando la decisión es cara de revertir: framework mayor, modelo de datos, flujo de lanzamiento/distribución, seguridad del sandbox, o reversión de una decisión previa.
- **Ver también:** reglas R1–R8 en el [`/AGENTS.md`](../../AGENTS.md) raíz y las secciones de decisiones en [`ARCHITECTURE.md`](../ARCHITECTURE.md#-14-decisiones-de-diseño-documentadas).

## Índice

| ADR | Decisión | Estado |
|-----|----------|--------|
| [0001](0001-orquestador-no-incluye-juego.md) | El launcher es un orquestador: no distribuye el juego | Accepted |
| [0002](0002-migracion-customtkinter-a-pyside6.md) | Migración de CustomTkinter a PySide6/Qt6 | Accepted |
| [0003](0003-namespace-unico-de-constantes.md) | Namespace único `constants.py` (grafo anti-circular) | Accepted |
| [0004](0004-perfiles-con-symlinks.md) | Perfiles vía symlinks | Accepted |
| [0005](0005-hotfix-via-version-json.md) | Hotfixes críticos vía `version.json` | Accepted |
| [0006](0006-dialogos-nativos-zenity.md) | Diálogos nativos zenity con fallback QFileDialog | Accepted |
| [0007](0007-repositorio-flatpak-dedicado.md) | Repositorio Flatpak dedicado `CianovaTeam/flatpak-app` | Accepted |
| [0008](0008-versionado-por-tag.md) | Versionado por tag con `build_info` estampado en build | Accepted |
| [0009](0009-carrusel-noticias.md) | Noticias como repositorio estático (`cianova-news`) | Accepted |
