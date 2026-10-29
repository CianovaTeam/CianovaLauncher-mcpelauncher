# ADR-0001: El launcher es un orquestador — no distribuye el juego

## Estado
Accepted

## Fecha
Retro-documentado (2026-10-29). Decisión original: inicio del proyecto (2025-12).

## Contexto
Minecraft Bedrock Edition para Linux no tiene distribución oficial. El motor open-source `mcpelauncher-manifest` puede cargar el juego desde APKs obtenidas legítimamente (la cuenta comprada en Google Play) o extraídas por el propio usuario. Cualquier distribución del juego (o de APKs ilícitas) por parte de un wrapper sería directamente responsabilidad del distribuidor.

## Decisión
CianovaLauncher **no incluye ni distribuye el juego**, APKs ni assets. Se limita a:
1. Orquestar el binario `mcpelauncher-client` (compilado por terceros) con flags/env-vars correctos.
2. Descargar versiones a través de la API oficial de Google Play **solo con las credenciales de una cuenta que posee la licencia del juego** (via `gplaydl`/`gplayver`).
3. Recibir APKs que el usuario obtiene por sus propios medios.

## Alternativas consideradas
### Empaquetar el APK con el launcher
- Pros: instalación Plug & Play.
- Contras: distribución ilícita de material propietario de Mojang/Microsoft; riesgo legal directo para el proyecto. **Rechazada.**

### Fork directo de mcpelauncher con GUI embebida
- Pros: una sola pieza.
- Contras: el proyecto nunca se registró como parte oficial del team de ChristopherHX/MCMrARM; acoplar la GUI al motor obliga a sincronizar releases con el upstream. **Rechazada** en favor de wrapper independiente.

## Consecuencias
- El launcher debe verificar que la versión instalada tiene `install_source` válido (`.install_source` metadata) para decidir si aplica el mod DRM (`libmcpelauncher-updates.so`).
- Los términos ya quedan aceptados explícitamente por el usuario en el SetupWizard antes de usar la app (`accepted_terms` config).
- Licencia GPL v3 + documento `Docs/LICENCE & TERMINOS y CONDICIONES.md`.
