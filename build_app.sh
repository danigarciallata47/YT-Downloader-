#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# build_app.sh  —  Compila YouTube Downloader como .app nativa para macOS
#                   Requiere Apple Silicon (arm64)
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON310="/opt/homebrew/bin/python3.10"
VENV=".venv"

# ── 1. Comprobar requisitos del sistema ───────────────────────────────────────
echo "🔍 Comprobando requisitos…"

if [ ! -f "$PYTHON310" ]; then
    echo "❌ Python 3.10 no encontrado en $PYTHON310"
    echo "   Instálalo con: brew install python@3.10"
    exit 1
fi

if ! command -v ffmpeg &>/dev/null && [ ! -f "/opt/homebrew/bin/ffmpeg" ]; then
    echo "❌ ffmpeg no encontrado"
    echo "   Instálalo con: brew install ffmpeg"
    exit 1
fi

# ── 2. Preparar entorno virtual ───────────────────────────────────────────────
echo "🐍 Preparando entorno virtual…"

if [ ! -f "$VENV/bin/python" ] || \
   ! "$VENV/bin/python" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>/dev/null; then
    echo "   Creando venv con Python 3.10…"
    rm -rf "$VENV"
    "$PYTHON310" -m venv "$VENV"
fi

"$VENV/bin/pip" install --quiet --upgrade pip

echo "📦 Instalando dependencias…"
"$VENV/bin/pip" install --quiet yt-dlp PyQt5 pyinstaller Pillow

# ── 3. Generar icono ──────────────────────────────────────────────────────────
echo "🎨 Generando icon.icns…"
"$VENV/bin/python" create_icon.py

# ── 4. Limpiar builds anteriores ──────────────────────────────────────────────
echo "🧹 Limpiando builds anteriores…"
rm -rf build dist __pycache__

# ── 5. Compilar .app ──────────────────────────────────────────────────────────
echo "🔨 Compilando .app (puede tardar 1–3 minutos)…"
"$VENV/bin/pyinstaller" YTDownloader.spec --clean --noconfirm

# ── 6. Verificar resultado ────────────────────────────────────────────────────
APP="dist/YouTube Downloader.app"
if [ -d "$APP" ]; then
    SIZE=$(du -sh "$APP" | cut -f1)
    echo ""
    echo "✅ Build completado"
    echo "   📁 $APP  ($SIZE)"
    echo ""
    echo "   Para instalar:"
    echo "   cp -r \"$APP\" /Applications/"
    echo ""
    echo "   Para abrir ahora:"
    echo "   open \"$APP\""
else
    echo "❌ Build fallido — revisa los errores anteriores"
    exit 1
fi
