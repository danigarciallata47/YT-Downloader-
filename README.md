# YouTube Downloader 🎬

Descargador de videos de YouTube multiplataforma (Windows & macOS) con interfaz gráfica.

## Instalación

### Requisitos previos

**Todos:**
- Python 3.9+
- pip

**macOS:**
```bash
brew install ffmpeg
```

**Windows:**
```bash
winget install ffmpeg
```

### Configuración

1. **Clonar/descargar el proyecto:**
```bash
cd "Documents/Python Projects/YT-Downloader-"
```

2. **Crear entorno virtual (si no existe):**
```bash
python3 -m venv .venv
source .venv/bin/activate  # macOS/Linux
# o
.venv\Scripts\activate  # Windows
```

3. **Instalar dependencias:**
```bash
pip install -r requirements.txt
```

## Uso

### 🍎 macOS (PyQt5)
```bash
./run.sh
# o directamente
python3 yt_downloader_mac.py
```

### 🪟 Windows (Tkinter)
```bash
python yt_downloader.py
```

## Características

✅ **Descarga de videos** a máxima calidad
✅ **Múltiples opciones de calidad** (Máx, 4K, 1080p, 720p, audio MP3)
✅ **Sin limitaciones de duración**  
✅ **Descarga de listas** de reproducción completas
✅ **Barra de progreso** en tiempo real
✅ **Log detallado** de descarga
✅ **Interfaz oscura** moderna y responsive
✅ **Multiplataforma** (Windows, macOS)
✅ **Anti-bloqueo YouTube** integrado

## Opciones de descarga

1. **Máxima disponible** - Mejor calidad posible
2. **Hasta 4K (2160p)** - Video 4K + audio
3. **Hasta 1080p** - Full HD + audio
4. **Hasta 720p** - HD + audio
5. **Solo audio (MP3)** - Extrae audio como MP3

## Cómo funciona

- La app usa **yt-dlp** (fork activo de youtube-dl) para descargar
- Incluye protecciones contra bloqueos de YouTube
- Automáticamente fusiona video + audio con **ffmpeg**
- Los videos se guardan en `~/Downloads` por defecto

## Solución de problemas

### "yt-dlp no está instalado"
```bash
pip install yt-dlp
```

### "ffmpeg no está instalado"
**macOS:**
```bash
brew install ffmpeg
```

**Windows:**
```bash
winget install ffmpeg
```

### Error "403 Forbidden"
Esto suele ser temporal. La app incluye opciones anti-bloqueo automáticas:
- User-Agent browserificado
- Geo-bypass habilitado
- Cliente web alternativo
- Socket timeout configurado

Si persiste, intenta:
1. Verificar que yt-dlp está actualizado: `pip install --upgrade yt-dlp`
2. Intentar descarga en otro momento
3. Revisar el log para más detalles

## Características técnicas

- **macOS:** PyQt5 (mejor compatibilidad)
- **Windows:** Tkinter (nativo)
- **Backend:** yt-dlp + ffmpeg
- **Threading:** Descargas sin bloquear UI
- **Streaming:** Procesamiento en tiempo real de progreso

## Autor

Creado para descargar videos de YouTube de forma fácil y rápida ⚡

