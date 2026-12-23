# 📝 Changelog — CianovaLauncher

Todos los cambios notables en este proyecto serán documentados en este archivo.  
El formato está basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/), y este proyecto se adhiere a [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [4.0.0] - Sin publicar (Rama: `feature/logs-tab`)

### 🎨 Añadido
- **Pestaña Logs Rediseñada**: Sistema de lectura incremental de logs por *chunks* en vivo que elimina parpadeos y congelamientos de interfaz. Incluye selector por marcas de tiempo e indicadores de sesión activa (punto verde) e históricas (punto gris).
- **Sistema de Hotfixes Críticos**: Notificación en tiempo real para re-publicaciones y parches urgentes sin cambio de versión base, soportando avisos obligatorios (`force: true`) u opcionales con persistencia de descartados.
- **Carrusel de noticias real**: la tarjeta *NOVEDADES* del PlayTab se alimenta del repositorio `CianovaTeam/cianova-news` (Minecraft Bedrock + Cianova) con imágenes, resumen breve y lector tipo feed con el documento completo. Incluye caché local (índice, documentos e imágenes), filtro en Ajustes → General (`Sin noticias` / `Solo Minecraft` / `Solo Cianova` / `Ambos`, por defecto ambos) y atribución a Minecraft Wiki (CC BY-NC-SA 3.0). Ver ADR-0009.
- **Barra lateral colapsable en Jugar**: flecha de contraer en el borde derecho del panel que reduce el ancho de 280 px a un raíl de iconos de 72 px con animación suave, tooltips en cada icono y estado recordado en `play_sidebar_collapsed`. Contraída, la flecha se oculta y aparece al pasar el ratón sobre el raíl. Libera espacio horizontal en pantallas pequeñas sin perder la navegación.
- **Escalado de UI ampliado**: nuevos presets de escala `0.75`, `0.8` y `0.9` además de `1.0`–`2.0`, para compensar escritorios HiDPI que ya escalan la sesión. El escalado fraccional usa `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough` para evitar saltos entre 100 % y 200 %.
- **Infraestructura CianovaTeam**: Migración de servicios, endpoints y recursos remotos al dominio oficial `cianovalauncher.org` y organización GitHub `CianovaTeam`.
- **Actualización automática desde el launcher (Portable/AppImage)**: al pulsar *Actualizar* en un aviso de versión u hotfix se abre una ventana de progreso, se descarga el asset correspondiente de la release de GitHub (`.tar.gz` o `AppImage`) y se aplica: en Portable se extrae y se intercambia la carpeta tras cerrar el launcher; en AppImage se valida y se reemplaza el archivo antes de relanzarlo. En Flatpak y builds de desarrollo se mantiene el enlace a la web oficial.
- **Soporte AppImage**: Pipeline de CI/CD para la generación automática de paquetes ejecutables portátiles para Linux con empaquetado de librerías nativas (`libzip.so.5`). El AppImage embebe update information (`gh-releases-zsync`) y publica un `.zsync` junto al binario, por lo que GearLever/AppImageUpdate pueden autoactualizarlo.

### 🔄 Cambiado
- **Mod DRM siempre actualizado**: `install_drm_mod()` dejó de usar el tag fijo `v1.0.0`; ahora consulta la última release publicada de `CianovaTeam/mcpelauncher-updates` vía API de GitHub en segundo plano (`DRMInstallWorker`), descarga el ZIP correspondiente a la arquitectura y elimina las versiones anteriores del mod para evitar cargar dos copias.
- **Aviso de actualización del Mod DRM**: al arrancar, si hay una release más reciente del Mod DRM que la instalada, se muestra un diálogo con las versiones instalada/disponible para actualizar en un clic o posponerlo (se recuerda la versión omitida). La franja del mod en la pestaña *Mods* también muestra el aviso y un botón *Actualizar*. La comprobación corre en un hilo aparte (`DRMUpdateCheckWorker`) sin bloquear la interfaz.
- **Versionado por tag**: la versión del binario se estampa desde el tag `vX.Y.Z` en CI (`scripts/stamp_version.py` → `src/build_info.py`), eliminando la edición manual de `VERSION_LAUNCHER`/`UPDATE_NAME`. Publicar es `git tag v4.0.0 && git push origin v4.0.0`; en desarrollo se reporta `0.0.0-dev` (ADR-0008).
- **Ventanas secundarias alineadas al design system**: Asistente de primer arranque, asistente de migración, gestor de addons, creador de skin packs, configuración de juego, changelog y menú de la bandeja adoptan la paleta del tema y el color de acento vivo (incluidos los accents personalizados). Los `QInputDialog` nativos se sustituyen por un input temático.
- **Diseño Adaptativo con FlowLayout**: La cabecera de la pestaña Play y los indicadores globales saltan dinámicamente de línea según el ancho de la ventana, evitando desbordamientos de interfaz.
- **Rediseño de la Pestaña Herramientas**: Transformación de botones planos a tarjetas interactivas con iconos vectoriales dibujados en tiempo de ejecución, insignias de estado (*badges*) y animación *hover* teñida con el color de acento.
- **Optimización de Modo Claro**: Mejora del contraste en tipografía secundaria (`#404040`) y bordes adaptativos en el tema claro para una lectura cómoda.
- **Tarjetas de Versión Ampliadas**: Incrementado el tamaño base a 200×200px con iconos de 96px para destacar la selección de versión.

### 🛠️ Corregido
- **Discord Rich Presence**: al cerrar el juego (o si falla el lanzamiento) la presencia vuelve a "Browsing launcher" en lugar de quedarse en "Playing"; las actualizaciones de RPC se serializan para evitar escrituras concurrentes al socket.
- **Carrusel de noticias clickeable**: hacer clic en la tarjeta abre el lector incluso cuando se muestran los avisos locales de respaldo sin índice remoto cacheado.
- **Inicio de sesión Microsoft (`mcpelauncher-webview`)**: se sanea el entorno Qt/locale heredado por los procesos hijos (sin escalado fraccional y con locale UTF-8), se empaqueta el runtime QtWebEngine/QML en portable y AppImage, se añaden las dependencias QML faltantes al mapa de dependencias nativas/AppImage y Flatpak reutiliza `io.qt.qtwebengine.BaseApp` sin duplicar el runtime.
- **Builds de desarrollo sin avisos de actualización**: `0.0.0-dev` ordena por debajo de cualquier release, así que la comprobación remota siempre ofrecía "actualizar". Ahora los builds dev omiten por completo la consulta de versión/hotfix (`is_dev_build`).
- **Carrusel de noticias estable**: el banner tiene altura acotada y el título/descripción reservan un número fijo de líneas; los textos largos se recortan con elipsis y tooltip. Cambiar de noticia ya no redimensiona la tarjeta ni mueve el resto del panel.
- **Avisos de actualización accionables**: el botón *Actualizar* de los diálogos de versión/hotfix inicia la autoactualización en Portable/AppImage o abre la página oficial (Flatpak/dev); antes cerraba el diálogo sin hacer nada. Los hotfixes forzados ya no se pueden ignorar (solo ofrecen *Actualizar*) y el botón secundario de los diálogos deja de usar el color de acento.
- **Hotfixes más rápidos**: la comprobación remota pasa de 24 h a 6 h y se repite periódicamente mientras la app está abierta (antes solo al arrancar).
- **Reintento de avisos ante fallo de red**: si la consulta de `version.json` falla por red o JSON inválido, se limpia la marca de última comprobación para reintentar en el siguiente sondeo (30 min) o al reabrir, en lugar de quedar bloqueada 6 h.
- **Publicación de `version.json`**: se movió a un job `publish` que depende de `release` y `appimage`, de modo que no se anuncia una versión con assets incompletos si falla el AppImage.
- **Rendimiento general**: caché LRU en la resolución de versiones, *debounce* en búsquedas, comprobación de sesión de Google fuera del hilo de UI, vista previa de capturas reducida a 900px y sin reconstrucción de rejillas cuando el escaneo no cambió.
- **Pestaña Packs**: los addons vuelven a listarse (mapeo de claves `folder`/`description`/`icon_path` → `type`/`desc`/`icon`).
- **Hojas de estilo**: eliminada la acumulación infinita de QSS al cambiar de tema en los asistentes y en la configuración de juego.
- **Ajustes**: la escala de UI se persiste como dato (antes se guardaba el texto `"1.5 (150%)"`, que rompía `QT_SCALE_FACTOR`).
- **CI**: dependencias instaladas desde `requirements.txt` (recupera `pypresence`/Discord RPC), icono correcto del AppImage y modo `dry_run` para probar el pipeline sin publicar.
- Eliminada la duplicación no deseada de fondos en las áreas de scroll de las pestañas Play y Herramientas.
- Corregida la lectura y resolución de archivos de log dentro del entorno aislado de Flatpak (`.var/app/org.cianova.Launcher`).
- Ajustado el hover CSS en selectores desplegables (`QComboBox`) eliminando bordes oscuros en la parte superior e inferior.

---

## [3.2.0] - 2026-08-03 — UI Update

### ⚙️ Añadido
- **Ajustes de Rendimiento Gráfico**: Opciones simples con un clic para forzar driver OpenGL (`MESA_LOADER_DRIVER_OVERRIDE`), OpenGL ES 3.2 (`MESA_GLES_VERSION_OVERRIDE=3.2`), desactivar VSync (`MESA_NO_ERROR=1`) y forzar GPU dedicada (`DRI_PRIME=1`).
- **Modo Claro Completo**: Extensión del tema claro a todas las ventanas secundarias (Configurador de Juego y Asistente de Migración).
- **Badges de Estado Vectoriales**: Insignias en vivo para estado de Shaders, Mod DRM y rango de compatibilidad de hardware en la pestaña Herramientas.

### 🔄 Cambiado
- **Iconografía de Perfiles**: Sustituidos los bloques genéricos por siluetas teñidas del color de acento de cada perfil.
- **Estructura de Ajustes**: Reorganización de opciones en categorías lógicas (General, Lanzamiento, Apariencia, Extras, Integraciones) eliminando el scroll infinito.
- **Límite de Logs**: Rotación automática a 5 MB por archivo con un máximo de 30 archivos históricos guardados.

### 🛠️ Corregido
- Solucionado el problema donde la pestaña Logs no encontraba la sesión activa al correr bajo el sandbox de Flatpak.

---

## [3.1.0] - 2026-06-28 — Refinements & New Features

### 📦 Añadido
- **Gestor Avanzado de Addons y Mods**: Detección de archivos `.zip` con múltiples manifiestos (separación automática de Resource Pack y Behavior Pack) y escaneo recursivo de subdirectorios en `mods/`.
- **Integración del Mod DRM**: Descarga e inyección del parche de actualizaciones desde compilación propia de Leimsoto para habilitar versiones de Google Play.
- **Control Fino de Carga de Mods**: Selector de estado "Cargar al inicio" por cada mod `.so`, pasado directamente al motor ejecutable (`-m`).
- **Modos de Inicio (`LaunchAction`)**: Opciones para cerrar el launcher, minimizar a la bandeja del sistema o mantener la interfaz abierta con monitor de proceso activo.

### 🔄 Cambiado
- **Prioridad en Instalación**: La pestaña APK Local pasa a ser la opción predeterminada sobre Google Play en el asistente de instalación.
- **Mapeo de Hardware**: Detección avanzada de arquitecturas ARM (NEON) y x86 (SSSE3) con timeouts en consultas GLX.

### 🛠️ Corregido
- Guardado atómico de configuraciones de mods (`.tmp` + `os.replace`) para evitar corrupción en cortes de energía o cierres repentinos.
- Ajuste del diálogo de progreso para evitar el recorte de textos explicativos largos.

---

## [3.0.0] - 2026-05-12 — The Qt6 Evolution

### 🔄 Añadido
- **Migración a PySide6 (Qt6)**: Reescritura total del sistema de interfaz (19 archivos UI) migrando de CustomTkinter a Qt6 nativo, eliminando congelamientos visuales y bloqueos de hilo principal.
- **Descargas Directas de Google Play**: Login seguro (`playdl.conf`), explorador de versiones estables y beta, e instalación desatendida mediante `gplaydl`.
- **Discord Rich Presence**: Integración dinámica vía `pypresence` mostrando estado de reposo ("Explorando launcher") o de juego ("Jugando Minecraft {versión}").
- **Asistentes Interactivos (`QWizard`)**: `MigrationWizard` de 5 pasos para importación de datos y `SetupWizard` de 7 pasos para bienvenida y primer inicio.
- **Motor de Personalización de Temas**: 12 paletas de color integradas, fondos de pantalla personalizados y stickers/marcas de agua configurables.

### 🗑️ Eliminado
- Eliminada la dependencia `customtkinter` y los selectores nativos obsoletos de Tkinter.

---

## [2.2.0] - 2026-03-01 — Management Update

### 👥 Añadido
- **Sistema Multiperfil**: Aislamiento transparente de mundos, recursos y configuraciones mediante enlaces simbólicos dinámicos en `games/com.mojang/`.
- **Gestor de Recursos Integrado**: Importación, exportación y alternancia de `.mcpack`, `.mcaddon`, `.mcworld` y `.mcworldtemplate`.

---

## [2.1.0] - 2026-02-17 — UserUI Update

### 🌍 Añadido
- **Internacionalización**: Introducción del sistema de idiomas (Español e Inglés iniciales).
- **Aceleración de Hardware**: Selectores independientes para NVIDIA Prime, Zink y soporte nativo para `gamemode`.

---

## [2.0.0] - 2026-01-02 — Rebranding & Core Architecture

### 🚀 Añadido
- Rebrand oficial de **MCPETool** a **CianovaLauncher**.
- Soporte para ejecución en contenedores aislados Flatpak.
- Creación automática de accesos directos `.desktop` en el menú del sistema.

---

## [1.0.0] - 2025-11-01 — Lanzamiento Inicial

### 📌 Añadido
- Primera versión funcional del lanzador gráfico para Minecraft Bedrock en distribuciones Linux.
- Instalación básica de APKs y ejecución del binario base `mcpelauncher-client`.
