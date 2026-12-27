# Changelog — CianovaLauncher

Todos los cambios notables en este proyecto se documentan en este archivo.
El formato está basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/) y este proyecto usa [Versionado Semántico](https://semver.org/lang/es/).

---

## [4.0.0] - Sin publicar

### Añadido
- **Pestaña Logs renovada:** lectura incremental de logs en vivo, selector de sesiones por fecha e indicador de sesión activa o histórica.
- **Avisos de hotfix:** notificaciones de parches urgentes o re-publicaciones sin cambiar la versión base. Los avisos obligatorios no se pueden omitir y los opcionales se pueden descartar.
- **Carrusel de noticias:** la tarjeta de Novedades de Jugar muestra noticias de Minecraft Bedrock y Cianova con imágenes, resumen y lector integrado, además de caché local y filtro en Ajustes → General (Sin noticias / Solo Minecraft / Solo Cianova / Ambos). La tarjeta mantiene un tamaño estable, abre el lector incluso sin conexión y recorta los textos largos con tooltip.
- **Paneles laterales colapsables en Jugar:** la barra de navegación izquierda y el panel derecho de Novedades y accesos rápidos se pueden contraer a un riel estrecho con animación. El estado se recuerda entre sesiones.
- **Marca de agua personalizable en Jugar:** el sticker configurado en Ajustes → Apariencia (imagen o texto, esquina, distancia, zoom y opacidad) se muestra como marca de agua en la tarjeta central de Jugar. Si no hay un sticker válido se usa la imagen predeterminada.
- **Actualización automática en Portable y AppImage:** al pulsar Actualizar en un aviso de versión o hotfix, el launcher descarga y aplica la nueva versión y se reinicia. En Flatpak se abre la página de descargas.
- **Paquete AppImage:** nueva distribución portable en un único archivo para Linux x86_64, compatible con GearLever y AppImageUpdate.
- **Escalado de interfaz ampliado:** nuevos valores de escala del 75 %, 80 % y 90 %, además del rango 100 %–200 %, para escritorios HiDPI.

### Cambiado
- **Mod de actualizaciones al día:** se consulta la última versión publicada, se descarga la variante de la arquitectura correspondiente y se eliminan las copias anteriores. Al iniciar, si hay una versión más reciente que la instalada, se avisa para actualizar o posponerlo; la pestaña Mods también muestra el aviso y un botón Actualizar.
- **Comprobación de versiones y hotfixes:** se repite cada 6 horas mientras la app está abierta y se reintenta en el siguiente sondeo si falla la red o el JSON es inválido, en lugar de esperar el intervalo completo.
- **Ventanas secundarias con el tema activo:** asistentes, gestor de addons, creador de skin packs, configuración de juego, changelog y menú de la bandeja siguen la paleta y el color de acento del launcher. Los cuadros de entrada de texto usan el estilo del launcher.
- **Cabecera de Jugar adaptable:** la cabecera y los indicadores se ajustan automáticamente al ancho de la ventana.
- **Pestaña Herramientas:** botones planos reemplazados por tarjetas interactivas con iconos vectoriales, insignias de estado y animación al pasar el cursor.
- **Modo claro:** mejor contraste de texto secundario y bordes adaptativos.
- **Tarjetas de versión más grandes:** tamaño base de 200×200 px con iconos de 96 px para facilitar la selección.

### Corregido
- **Discord Rich Presence:** al cerrar el juego o si falla el lanzamiento, el estado vuelve a "Explorando launcher" en lugar de quedarse en "Jugando"; las actualizaciones de presencia se envían de forma ordenada.
- **Inicio de sesión de Microsoft:** se limpia el entorno Qt/locale de los procesos hijos y se incluye el runtime QtWebEngine/QML necesario en Portable, AppImage y Flatpak.
- **Avisos de actualización:** el botón Actualizar de los diálogos de versión y hotfix ejecuta la actualización en Portable/AppImage o abre la página oficial en Flatpak. Los hotfix obligatorios solo ofrecen Actualizar y los botones secundarios dejan de usar el color de acento.
- **Rendimiento general:** caché de versiones, búsquedas más fluidas, comprobación de la sesión de Google fuera del hilo de interfaz, vista previa de capturas más ligera y sin reconstruir rejillas cuando el escaneo no cambia.
- **Pestaña Packs:** los addons vuelven a listarse correctamente.
- **Ajustes:** la escala de interfaz se guarda como valor numérico y se aplica correctamente.
- **Hojas de estilo:** se evita la acumulación de estilos al cambiar de tema en asistentes y configuración de juego.
- **Fondos:** eliminada la duplicación en las áreas de desplazamiento de Jugar y Herramientas.
- **Logs en Flatpak:** corregida la lectura y resolución de rutas dentro del sandbox.
- **Desplegables:** corregido el hover de `QComboBox` que mostraba bordes oscuros arriba y abajo.

---

## [3.2.0] - 2026-08-03 — UI Update

### Añadido
- **Ajustes de rendimiento gráfico:** opciones con un clic para forzar driver OpenGL (`MESA_LOADER_DRIVER_OVERRIDE`), OpenGL ES 3.2 (`MESA_GLES_VERSION_OVERRIDE=3.2`), desactivar VSync (`MESA_NO_ERROR=1`) y forzar GPU dedicada (`DRI_PRIME=1`).
- **Modo claro completo:** extendido al Configurador de Juego y al Asistente de Migración.
- **Insignias de estado vectoriales:** indicadores en vivo del estado de shaders, mod de actualizaciones y compatibilidad de hardware en la pestaña Herramientas.

### Cambiado
- **Iconografía de perfiles:** siluetas teñidas con el color de acento en lugar de bloques genéricos.
- **Ajustes reorganizados:** opciones agrupadas en General, Lanzamiento, Apariencia, Extras e Integraciones, sin scroll infinito.
- **Límite de logs:** rotación automática a 5 MB por archivo con un máximo de 30 archivos históricos.

### Corregido
- **Logs en Flatpak:** la pestaña Logs vuelve a encontrar la sesión activa dentro del sandbox.

---

## [3.1.0] - 2026-06-28 — Refinements & New Features

### Añadido
- **Gestor avanzado de addons y mods:** detección de archivos `.zip` con múltiples manifiestos (separación automática de Resource Pack y Behavior Pack) y escaneo recursivo de subdirectorios en `mods/`.
- **Integración del mod de actualizaciones:** descarga e instalación del parche necesario para habilitar las versiones de Google Play.
- **Control de carga de mods:** opción "Cargar al inicio" por cada mod `.so`, aplicada al arrancar el juego.
- **Modos de inicio:** opciones para cerrar el launcher, minimizarlo a la bandeja del sistema o mantener la interfaz abierta con monitor de proceso.

### Cambiado
- **Instalación de APK local:** pasa a ser la opción predeterminada en el asistente en lugar de Google Play.
- **Detección de hardware:** mejor soporte para arquitecturas ARM (NEON) y x86 (SSSE3), con tiempos de espera en consultas GLX.

### Corregido
- **Configuración de mods:** guardado atómico para evitar corrupción ante cortes de energía o cierres inesperados.
- **Diálogo de progreso:** evita recortar textos explicativos largos.

---

## [3.0.0] - 2026-05-12 — The Qt6 Evolution

### Añadido
- **Migración a PySide6 (Qt6):** reescritura completa de la interfaz (19 archivos) desde CustomTkinter a Qt6, eliminando bloqueos y congelamientos.
- **Descargas directas de Google Play:** inicio de sesión seguro, selector de versiones estables y beta, e instalación desatendida.
- **Discord Rich Presence:** estado "Explorando launcher" en reposo y "Jugando Minecraft {versión}" en partida.
- **Asistentes interactivos:** asistente de migración de 5 pasos y asistente de configuración inicial de 7 pasos.
- **Personalización de temas:** 12 paletas de color, fondos de pantalla y stickers/marcas de agua configurables.

### Eliminado
- **CustomTkinter:** eliminada la dependencia y los selectores nativos de Tkinter.

---

## [2.2.0] - 2026-03-01 — Management Update

### Añadido
- **Sistema multiperfil:** aislamiento de mundos, recursos y configuraciones mediante enlaces simbólicos en `games/com.mojang/`.
- **Gestor de recursos integrado:** importación, exportación y alternancia de `.mcpack`, `.mcaddon`, `.mcworld` y `.mcworldtemplate`.

---

## [2.1.0] - 2026-02-17 — UserUI Update

### Añadido
- **Internacionalización:** sistema de idiomas con español e inglés.
- **Aceleración por hardware:** selectores independientes para NVIDIA Prime, Zink y soporte para GameMode.

---

## [2.0.0] - 2026-01-02 — Rebranding & Core Architecture

### Añadido
- **Cambio de nombre:** MCPETool pasa a llamarse CianovaLauncher.
- **Soporte Flatpak:** ejecución en contenedor aislado.
- **Accesos directos:** creación automática de accesos `.desktop` en el menú del sistema.

---

## [1.0.0] - 2025-11-01 — Lanzamiento Inicial

### Añadido
- Primera versión funcional del lanzador gráfico para Minecraft Bedrock en Linux.
- Instalación básica de APKs y ejecución del binario `mcpelauncher-client`.
