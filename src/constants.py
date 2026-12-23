# ==========================================
# SYSTEM DEPENDENCY MAP
# ==========================================
DEPENDENCY_MAP = {
    "APT": [
        "libcurl4t64", "libssl3t64", "libx11-6", "libxext6", "libxi6",
        "libxrandr2", "libxcursor1", "libxfixes3", "libxrender1",
        "libasound2t64", "libpulse0", "libsystemd0",
        "libgl1", "libegl1", "libgles2",
        "libgl1-mesa-dri", "mesa-vulkan-drivers",
        "libudev1", "libevdev2",
        "libpng16-16t64", "zlib1g",
        "libdbus-1-3",
        "libxkbcommon0", "libfontconfig1", "libfreetype6",
        "libgbm1", "libdrm2",
        "libzip4t64",
        "libqt6core6t64", "libqt6gui6t64", "libqt6widgets6t64",
        "libqt6network6t64",
        "libqt6webenginecore6", "libqt6webenginewidgets6",
        "libqt6webenginequick6",
        "libqt6qml6", "libqt6webchannel6",
        "qml6-module-qtquick", "qml6-module-qtquick-window",
        "qml6-module-qtquick-controls", "qml6-module-qtquick-layouts",
        "qml6-module-qtwebchannel", "qml6-module-qtwebengine",
        "qml6-module-qtwebengine-controlsdelegates",
        "zenity", "unzip"
    ],
    "DNF": [
        "libcurl", "openssl-libs", "libX11", "libXext", "libXi",
        "libXrandr", "libXcursor", "libXfixes", "libXrender", "alsa-lib",
        "pulseaudio-libs", "systemd-libs",
        "mesa-libGL", "mesa-libEGL", "mesa-libGLES",
        "mesa-dri-drivers", "mesa-vulkan-drivers",
        "libevdev", "libpng", "zlib",
        "dbus-libs",
        "libxkbcommon", "fontconfig", "freetype",
        "mesa-libgbm", "libdrm",
        "SDL3",
        "libzip",
        "qt6-qtbase", "qt6-qtwebengine", "qt6-qtdeclarative",
        "zenity", "unzip"
    ],
    "PACMAN": [
        "curl", "openssl", "libx11", "libxext", "libxi", "libxrandr",
        "libxcursor", "libxfixes", "libxrender", "alsa-lib", "pulseaudio",
        "systemd-libs",
        "libglvnd", "mesa", "vulkan-icd-loader",
        "libevdev", "libpng", "zlib",
        "dbus",
        "libxkbcommon", "fontconfig", "freetype2",
        "libdrm",
        "sdl3",
        "libzip",
        "qt6-base", "qt6-webengine", "qt6-declarative",
        "zenity", "unzip"
    ]
}


# ==========================================
# GLOBAL CONSTANTS AND CONFIGURATION
# ==========================================
import os

from src.build_info import RELEASE_NAME as _RELEASE_NAME
from src.build_info import VERSION as VERSION_LAUNCHER

# --- Application Information ---
APP_NAME = "CianovaLauncher"
# VERSION_LAUNCHER is stamped by CI from the release tag
# (scripts/stamp_version.py). Dev builds report "0.0.0-dev"; never hand-edit
# a release version here.

BINARY_VERSION_INFO = "v1.7.4-official"  # Default for Flatpak or if not found
BINARY_VERSION_FALLBACK = "PreCompiled Binaries from mcpelauncher Github"
DEVELOPERS = "@PlaGaPlusDev, @Leimsoto and @DarkAnubis0100"
UPDATE_NAME = _RELEASE_NAME or "UI Update"
CHANGELOG = f"{UPDATE_NAME}: {APP_NAME} {VERSION_LAUNCHER}"
CREDITOS = f"Dev: {DEVELOPERS}\nProyecto: {APP_NAME}"
import re
from src.utils.resource_path import resource_path


def _load_legal_text():
    paths = [
        resource_path("Docs/LICENCE & TERMINOS y CONDICIONES.md"),
        os.path.join(os.path.dirname(os.path.dirname(__file__)),
                     "Docs/LICENCE & TERMINOS y CONDICIONES.md"),
    ]
    for path in paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    text = f.read()
                text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
                text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
                return text.strip()
            except Exception:
                pass
    return "(Legal text not available)"

LEGAL_TEXT = _load_legal_text()

# --- Setup Wizard Strings ---
FLATPAK_REQUIRED_RUNTIMES = [
    "org.kde.Platform//6.9",
    "io.qt.qtwebengine.BaseApp//6.9",
    "org.freedesktop.Platform.GL.default",
    "org.freedesktop.Platform.VAAPI.Intel"
]

# --- Paths and File Names ---
HOME_DIR = os.path.expanduser("~")
FLATPAK_INFO_FILE = "/.flatpak-info"
DEFAULT_FLATPAK_ID = "org.cianova.Launcher"
MCPELAUNCHER_FLATPAK_ID = "com.mcpelauncher.MCPELauncher"

# Data paths (preserving existing structure)
FLATPAK_DATA_DIR = ".var/app"
MCPELAUNCHER_DATA_SUBDIR = "data/mcpelauncher"
LOCAL_SHARE_DIR = ".local/share/mcpelauncher"

# Configuration file names
CONFIG_FILE_NAME = "cianovalauncher-config.json"
OLD_CONFIG_FILE_NAME = "config.json"

# Directory names
VERSIONS_DIR = "versions"
PROFILES_DIR = "profiles"
DISABLED_PACKS_DIR = "disabled_packs"
MODS_DIR = "mods"
WORLDS_DIR = "games/com.mojang/minecraftWorlds"
SCREENSHOTS_DIR = "games/com.mojang/Screenshots"
SCREENSHOTS_DIR_ALT = "games/com.mojang/screenshots"
MINECRAFT_PE_DIR_ALT = "games/com.mojang/minecraftpe"
OPTIONS_FILE = "options.txt"
BACKUP_DIR = "MCPELauncher-OLD"
APPLICATIONS_DIR = ".local/share/applications"
DESKTOP_SHORTCUT_NAME = "cianova-launcher.desktop"


# Client ID — create app at https://discord.com/developers/applications and paste the ID.
DISCORD_DEFAULT_CLIENT_ID = "1505628404362248213"

# (MODE_* and STYLE_* are imported from values.py at the end of the file)


# --- Interface Colors ---
COLOR_PRIMARY_GREEN = "#2cc96b"
COLOR_PRIMARY_GREEN_HOVER = "#229e54"
COLOR_BLUE_BUTTON = "#1f6aa5"
COLOR_RED_BUTTON = "#ef4444"
COLOR_RED_BUTTON_HOVER = "#dc2626"
COLOR_PURPLE_BUTTON = "#a855f7"
COLOR_PURPLE_BUTTON_HOVER = "#9333ea"
COLOR_YELLOW_BUTTON = "#fca311"
COLOR_YELLOW_BUTTON_HOVER = "#d68c0e"
COLOR_GRAY_BUTTON = "#64748b"
COLOR_GRAY_BUTTON_HOVER = "#475569"
COLOR_GREEN_BUTTON = "#22c55e"
COLOR_GREEN_BUTTON_HOVER = "#16a34a"
COLOR_ORANGE_BUTTON = "#f97316"
COLOR_ORANGE_BUTTON_HOVER = "#ea580c"
COLOR_SELECTED_GREEN = "#15803d"

CORNER_RADIUS = 12
RADIUS_SMALL = 8
RADIUS_TINY = 4
RADIUS_BUTTON = 18
RADIUS_INPUT = 8
BTN_HEIGHT = 34
SECTION_PADDING = 10
ELEMENT_SPACING = 6

# --- Theme Color Map & Dimensions ---
# General
THEME_COLOR_MAP = {
    "blue": "#1f6aa5",      # Classic Blue
    "green": "#2cc96b",     # Vibrant Green
    "red": "#ef4444",       # Bright Red
    "orange": "#f97316",    # Bright Orange
    "purple": "#a855f7",    # Bright Purple
    "yellow": "#eab308",    # Bright Yellow
    "dark-blue": "#1e40af", # Deeper Royal Blue
    "gray": "#64748b",      # Slate Gray
    "cyan": "#06b6d4",      # Cyan
    "midnight": "#334155",  # Slate Blue-Grey (Visible Midnight)
    "cherry": "#991b1b",    # Deep Cherry Red
    "ocean": "#0e7490"      # Deep Teal/Ocean
}
VERSION_MANIFEST_URL = "https://raw.githubusercontent.com/PlaGaPlusDev/mcpelauncher-versiondb/master/versions.{arch}.json.min"

# ── Update checker ──
UPDATE_CHECK_URL = "https://cianovateam.github.io/flatpak-app/version.json"  # Repositorio dedicado: CianovaTeam/flatpak-app (vía GitHub Pages)
# 6h: los hotfixes llegan el mismo día sin generar tráfico apreciable (JSON pequeño).
UPDATE_CHECK_INTERVAL = 6 * 3600
# Página oficial de descarga; se usa como fallback (Flatpak/dev/errores).
UPDATE_PAGE_URL = "https://cianovalauncher.org/"
# Descarga directa de assets de las releases de GitHub (Portable/AppImage).
UPDATE_DOWNLOAD_BASE = "https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher/releases/download"
VERSION_WARNINGS_URL = "https://raw.githubusercontent.com/PlaGaPlusDev/mcpelauncher-versiondb/master/version-warnings.json"

# ── News feed (repo: CianovaTeam/cianova-news) ──
NEWS_INDEX_URL = "https://cianovateam.github.io/cianova-news/news.json"
NEWS_INDEX_MIRROR = "https://cdn.jsdelivr.net/gh/CianovaTeam/cianova-news@main/news.json"
# Base de los documentos Markdown (el índice apunta a "news/<id>.md").
NEWS_DOC_BASE = "https://cianovateam.github.io/cianova-news/"
NEWS_DOC_MIRROR_BASE = "https://cdn.jsdelivr.net/gh/CianovaTeam/cianova-news@main/"
# Mismo ritmo que el update checker: el índice pesa pocos KB.
NEWS_CHECK_INTERVAL = 6 * 3600
# El carrusel muestra como máximo 6; el feed lista hasta 30.
NEWS_CAROUSEL_ITEMS = 6
NEWS_FEED_ITEMS = 30
# Caché: solo lo reciente. Docs e imágenes se podan por LRU/tamaño.
NEWS_CACHE_DIR = os.path.join(HOME_DIR, ".cache", "mcpelauncher", "news")
NEWS_MAX_DOCS = 10
NEWS_MAX_IMAGE_BYTES = 2 * 1024 * 1024
NEWS_MAX_DOC_BYTES = 512 * 1024
NEWS_MAX_CACHE_BYTES = 10 * 1024 * 1024
NEWS_IMAGE_TIMEOUT = 12
NEWS_DOC_TIMEOUT = 8
# Solo se descargan imágenes de estos hosts (https obligatorio).
NEWS_ALLOWED_IMAGE_HOSTS = (
    "launchercontent.mojang.com",
    "raw.githubusercontent.com",
    "cdn.jsdelivr.net",
    "cianovalauncher.org",
    "cianovateam.github.io",
)



# ═══════════════════════════════════════════
#  Re-export from sub-modules
#  (Keep constants as the single namespace)
# ═══════════════════════════════════════════

from .core.values import *
from .core.config_keys import *
from .core.ui_strings import *

# Derive UI_COLOR_THEMES from THEME_COLOR_MAP to keep a single source of truth
UI_COLOR_THEMES = list(THEME_COLOR_MAP.keys())

# ── Translation lookup (fallback; overridden by language_manager at startup) ──
_FORMAT_VARS = {
    "VERSION_LAUNCHER": VERSION_LAUNCHER,
    "APP_NAME": APP_NAME,
}


def _t_fallback(key, **kwargs):
    val = globals().get(key, f"!{key}!")
    if isinstance(val, str):
        try:
            val = val.format(**_FORMAT_VARS)
        except (KeyError, ValueError):
            pass
        if kwargs:
            try:
                val = val.format(**kwargs)
            except KeyError:
                pass
    return val

t = _t_fallback
