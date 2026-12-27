<div align="center">

# <img src="assets/media/icon.png" width="48" height="48" alt="CianovaLauncher"> CianovaLauncher

**Launcher gráfico para Minecraft: Bedrock Edition en Linux**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://www.qt.io/qt-for-python)
[![Flatpak](https://img.shields.io/badge/Platform-Flatpak-4A90D9?style=for-the-badge&logo=flatpak&logoColor=white)](https://flatpak.org/)
[![Linux](https://img.shields.io/badge/OS-Linux-FCC624?style=for-the-badge&logo=linux&logoColor=black)](https://www.kernel.org/)
[![Versión](https://img.shields.io/badge/estable-3.2-blue?style=for-the-badge)](Docs/Changelog.md)
[![License](https://img.shields.io/badge/License-GPL%20v3-red?style=for-the-badge)](Docs/LICENCE%20%26%20TERMINOS%20y%20CONDICIONES.md)

[🌐 cianovalauncher.org](https://cianovalauncher.org/) · [📘 Manual de uso](Docs/MANUAL%20DE%20USO.md) · [📦 Releases](https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher/releases)

</div>

**CianovaLauncher** es una interfaz gráfica moderna para gestionar, instalar y personalizar **Minecraft: Bedrock Edition** en Linux. Funciona en conjunto con los binarios de [mcpelauncher-manifest](https://github.com/minecraft-linux/mcpelauncher-manifest), ofreciendo una experiencia completa sin incluir el juego ni APKs.

> **Estado:** versión estable **3.2** · versión en desarrollo **4.0.0** (`feature/logs-tab`, aún sin publicar). Consulta el [Changelog](Docs/Changelog.md) para el detalle.

---

## ✨ Características

- **Gestión de versiones:** instala desde APK local o Google Play (requiere cuenta con el juego comprado), con perfiles aislados mediante Symlinks, iconos personalizados y accesos directos.
- **Lanzamiento configurable:** selecciona mods, variables de entorno, GameMode, Nvidia Prime, Modo Zink, opciones de OpenGL/GLES y Discord Rich Presence.
- **Mod DRM automático:** detecta, instala y actualiza el mod DRM de `mcpelauncher-updates` cuando la versión lo necesita.
- **Gestor de recursos (Addons):** administra mundos, resource packs, behavior packs y mods; integración con [mcpelauncher-moddb](https://github.com/minecraft-linux/mcpelauncher-moddb) y creación de skin packs.
- **Logs rediseñados:** lectura incremental en vivo, indicador de sesión activa e historial de sesiones.
- **Carrusel de noticias:** novedades de Minecraft Bedrock y Cianova con lector integrado y filtros configurables.
- **Actualizaciones y hotfixes:** avisos de nuevas versiones y parches críticos; autoactualización en Portable y AppImage.
- **Personalización:** 12 temas de color, modo claro/oscuro/sistema, fondos, sticker/watermark configurable (también en PlayTab), escalado DPI y 7 idiomas.
- **Interfaz adaptativa Qt6/PySide6:** paneles laterales colapsables, modo compacto y diseño responsive.
- **Asistente de configuración:** guía paso a paso en el primer inicio (idioma, términos, tema, instalación y más).

---

## 🚀 Instalación

### Requisitos

- Linux **x86_64**.
- **Flatpak** para los métodos Flatpak ([configuración inicial](https://flathub.org/en/setup)).
- **OpenGL ES 3.0** para las versiones modernas de Minecraft Bedrock.
- Conexión a Internet para la instalación y las actualizaciones.

> En distros con permisos estrictos sin `flatpak-spawn`, el launcher usará únicamente los binarios disponibles dentro del Flatpak.

### Flatpak (recomendado)

#### Método express

Instala Flatpak, los runtimes y el launcher en un solo paso:

```bash
curl -fsSL https://cianovalauncher.org/install.sh | bash
```

> Puedes [revisar el script](https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher/blob/gh-pages/install.sh) antes de ejecutarlo.

#### Repositorio Flatpak (actualizaciones automáticas)

Añade el repositorio y instala el launcher:

```bash
flatpak remote-add --user --if-not-exists CianovaLauncher \
  https://cianovateam.github.io/flatpak-app/CianovaLauncher.flatpakrepo
flatpak install --user CianovaLauncher org.cianova.Launcher
```

Si falta algún runtime, instálalo con:

```bash
flatpak install org.kde.Platform//6.10 io.qt.qtwebengine.BaseApp//6.10
```

#### Bundle `.flatpak`

Descarga `CianovaLauncher-vX.Y.Z.flatpak` desde las [Releases](https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher/releases) e instálalo con:

```bash
flatpak install --user CianovaLauncher-vX.Y.Z.flatpak
```

Recuerda instalar los runtimes indicados arriba si no los tienes.

### Portable (`.tar.gz`)

Descarga `CianovaLauncher-vX.Y.Z.tar.gz` desde las [Releases](https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher/releases), extráelo y ejecuta:

```bash
tar -xzf CianovaLauncher-vX.Y.Z.tar.gz
cd CianovaLauncher-vX.Y.Z
./CianovaLauncher.sh
```

El paquete portable incluye los binarios y librerías necesarias.

### AppImage

Descarga `CianovaLauncher-vX.Y.Z-x86_64.AppImage` desde las [Releases](https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher/releases), dale permisos de ejecución y ábrelo:

```bash
chmod +x CianovaLauncher-vX.Y.Z-x86_64.AppImage
./CianovaLauncher-vX.Y.Z-x86_64.AppImage
```

El AppImage incluye información de actualización (`gh-releases-zsync`) y publica un archivo `.zsync`, por lo que también puede actualizarse con GearLever o AppImageUpdate.

### Desde código fuente

```bash
git clone https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher.git
cd CianovaLauncher-mcpelauncher
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
./run.sh
```

También puedes ejecutarlo con `python -m src.main` (desde la raíz y con el entorno virtual activo). Para builds, tests y argumentos de línea de comandos, consulta la [guía de desarrollo](Docs/USAGE.md).

---

## 📚 Documentación

| Documento | Contenido |
|-----------|-----------|
| [Manual de uso](Docs/MANUAL%20DE%20USO.md) | Guía para usuarios finales: instalación, pestañas, funciones y solución de problemas. |
| [Arquitectura](Docs/ARCHITECTURE.md) | Capas, módulos, flujos internos, modos de binarios y decisiones de diseño. |
| [Uso y desarrollo](Docs/USAGE.md) | Setup del entorno, builds, tests, argumentos CLI, depuración y configuración. |
| [Referencia de API](Docs/API_REFERENCE.md) | Módulos, clases y funciones públicas del código. |
| [Contribuir](Docs/CONTRIBUTING.md) | Convenciones de código, workflow de PR, releases, hotfixes y checklist. |
| [Changelog](Docs/Changelog.md) | Historial de cambios por versión (Keep a Changelog). |
| [ADRs](Docs/adr/README.md) | Registro de decisiones arquitectónicas (ADR-0001 a ADR-0009). |
| [Guía para agentes](AGENTS.md) | Onboarding y reglas críticas para agentes IA (resumen ejecutivo). |
| [Guía extendida para agentes](Docs/AGENTS.md) | Contexto adicional y navegación detallada del repositorio. |
| [Handoff](Docs/HANDOFF.md) | Snapshot del proyecto y estado de preparación del próximo desarrollo. |
| [Licencia y términos](Docs/LICENCE%20%26%20TERMINOS%20y%20CONDICIONES.md) | Naturaleza del proyecto, atribución de terceros y condiciones de uso. |
| [Licencia GPL v3](LICENSE) | Texto completo de la licencia GNU GPL v3. |

---

## 🛠️ Desarrollo y contribución

¿Quieres contribuir? Lee primero [CONTRIBUTING.md](Docs/CONTRIBUTING.md) y, si eres un agente IA, [AGENTS.md](AGENTS.md).

Comandos frecuentes (con el entorno virtual activo):

```bash
# Ejecutar en desarrollo
./run.sh

# Ejecutar los tests sin display
QT_QPA_PLATFORM=offscreen python -m pytest tests/ -q

# Compilar el paquete portable (PyInstaller)
./build.sh

# Compilar el Flatpak (requiere el portable ya compilado)
./build-flatpak.sh
```

---

## ⚖️ Términos y condiciones (resumen)

El uso de esta herramienta implica la aceptación de los siguientes puntos:

1. **Independencia:** este launcher es una interfaz visual independiente y **no incluye el juego ni APKs** de forma ilícita.
2. **Atribución:** se reconoce el trabajo del proyecto **MCPELauncher** (ChristopherHX, MCMrARM y equipo) como base técnica esencial, así como el uso de las APIs de Google Play.
3. **No lucrativo:** esta herramienta es gratuita y de código abierto bajo **GPL v3**. Mantengamos el espíritu colaborativo.
4. **Responsabilidad:** los desarrolladores no se hacen responsables por pérdida de datos, problemas de cuenta o fallos derivados del uso indebido.

> 📄 Consulta el documento completo en [Licencia y términos](Docs/LICENCE%20%26%20TERMINOS%20y%20CONDICIONES.md) y el texto legal en [LICENSE](LICENSE).

---

<div align="center">

**Hecho con ❤️ y 🤖 para la comunidad Linux.**

</div>
