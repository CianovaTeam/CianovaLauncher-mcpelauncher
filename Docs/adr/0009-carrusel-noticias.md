# ADR-0009: Noticias como repositorio estático (`cianova-news`)

## Estado
Accepted

## Fecha
2026-11-21

## Contexto
El PlayTab ya tenía una tarjeta `NOVEDADES` (`NewsCarouselCard`) con cuatro textos
hardcodeados, sin imágenes, sin clic y sin forma de publicar contenido nuevo sin
compilar otra versión del launcher. Se quería:

- Noticias de **Minecraft Bedrock** (últimas versiones) y de **Cianova**.
- Un carrusel con título, resumen breve e imagen.
- Un lector tipo feed con el documento completo.
- Publicar sin tocar el launcher (workflows de GitHub).
- Que el launcher siga siendo ligero en el Atom x5-E8000 / 1.8 GB.

Restricciones:

- Nada de dependencias nuevas en el launcher (solo stdlib + PySide6).
- El contenido de la wiki es **CC BY-NC-SA 3.0**: hay que atribuir y no copiar la página entera.
- El launcher no debe bloquear el arranque esperando red.

## Decisión

1. **Repositorio dedicado `CianovaTeam/cianova-news`** con un índice estático
   `news.json` y un documento Markdown por noticia (`news/<id>.md`).
2. **Servido por GitHub Pages** (`https://cianovateam.github.io/cianova-news/`) con
   **espejo jsDelivr** (`cdn.jsdelivr.net/gh/CianovaTeam/cianova-news@main/`).
   `.nojekyll` desactiva Jekyll para servir los `.md` en crudo.
3. **Esquema versionado** (`schema: 1`): `id`, `type` (`minecraft` | `cianova`),
   `title`/`summary` por idioma (`es`/`en`), `image`, `doc`, `url`, `published`,
   `version`, `source`, `has_doc`. Campos desconocidos se ignoran.
4. **Scraper de Minecraft** (`scripts/scrape_minecraft.py`): usa el feed oficial
   `launchercontent.mojang.com/v2/bedrockPatchNotes.json` (cuerpo ya en JSON) y el
   intro renderizado de `es.minecraft.wiki` para el resumen en español. Solo se
   guarda el intro corto, con atribución y enlace.
5. **Noticias de Cianova**: `workflow_dispatch` (`add-news.yml`) y sincronización
   automática de releases del launcher (`sync-releases.yml`).
6. **Caché en el launcher** (`~/.cache/mcpelauncher/news/`): índice refrescado
   cada 6 h (JSON de pocos KB), documentos bajo demanda (máx. 10, LRU) e imágenes
   de las tarjetas (máx. 10 MB, hosts permitidos).
7. **UI**: `NewsCarouselCard` pasa a ser data-driven; el clic abre
   `NewsFeedDialog` (lista + detalle Markdown). En Ajustes → General hay un combo
   `Sin noticias / Solo Minecraft / Solo Cianova / Ambos` (por defecto `Ambos`).
8. **Red en hilos aparte** (`NewsIndexWorker`, `NewsDocWorker`, `NewsImageWorker`):
   primero se pinta la caché local y luego se sustituye si llega el índice.

## Alternativas consideradas
### Publicar el feed dentro de `flatpak-app`
- Pros: reutiliza el dominio que ya usa el update checker.
- Contras: mezcla binarios de distribución con contenido editorial; el repo crece
  y cada noticia obliga a tocar el deploy de Flatpak. **Rechazada.**

### Publicar el feed en `mcpelauncher-versiondb`
- Pros: ya tiene scraper y mirror jsDelivr.
- Contras: ese repo es de terceros (PlaGaPlusDev) y versiones de Minecraft; las
  noticias de Cianova no pintan nada ahí. **Rechazada.**

### RSS/HTML scraping de minecraft.net
- Pros: fuente "oficial" de noticias generales.
- Contras: HTML frágil, sin licencia clara para republicar y sin cuerpo estructurado.
  El JSON de Mojang es estable y ya trae el cuerpo. **Rechazada.**

### Traducir automáticamente el cuerpo al español
- Pros: contenido bilingüe completo.
- Contras: coste, calidad y licencia. Se usa el intro de la wiki ES para el resumen
  y el cuerpo oficial en inglés para el detalle. **Rechazada.**

### Dependencia `markdown`/`requests` en el launcher
- Pros: renderizado más rico.
- Contras: `QTextBrowser.setMarkdown()` ya existe y `urllib` es stdlib. **Rechazada.**

## Consecuencias

- El launcher gana una fuente de contenido sin releases nuevas.
- El repo `cianova-news` es la única pieza que se pushea; el launcher sigue local.
- Si `cianova-news` cae, el launcher usa la caché y, si no hay, los cuatro textos
  locales de bienvenida. Nunca bloquea el arranque.
- El filtro se guarda en `news_filter` y el último chequeo en `news_last_check`
  (6 h, con poll cada 30 min mientras la app está abierta).
- Riesgo de licencia mitigado: solo intro + atribución + enlace; imágenes
  hotlinkeadas desde el CDN de Mojang y nunca rehospedadas.
- El contrato del índice está cubierto por `tests/test_news_service.py`; el
  workflow del repo valida el esquema en cada push.
