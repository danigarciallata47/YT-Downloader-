#!/usr/bin/env python3
"""
YouTube Downloader — macOS Desktop App
Requires: yt-dlp, PyQt5, ffmpeg, deno
"""

import sys
import os
import shutil
import threading
import yt_dlp

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QRadioButton, QButtonGroup,
    QProgressBar, QTextEdit, QFileDialog, QMessageBox, QFrame,
)
from PyQt5.QtCore import pyqtSignal, QObject, QThread
from PyQt5.QtGui import QFont


# ── PATH setup ────────────────────────────────────────────────────────────────
# Cuando la app corre como .app bundle, el PATH del sistema no incluye Homebrew.
# Añadimos el directorio bin/ del bundle (ffmpeg + deno) y los paths de Homebrew.

def _setup_path():
    paths = []
    if hasattr(sys, "_MEIPASS"):
        paths.append(os.path.join(sys._MEIPASS, "bin"))
    paths += ["/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin"]
    current = os.environ.get("PATH", "")
    os.environ["PATH"] = os.pathsep.join(paths + [current])

_setup_path()


# ── Constants ─────────────────────────────────────────────────────────────────

WINDOW_WIDTH  = 660
WINDOW_HEIGHT = 740

BG      = "#1a1a1a"
SURFACE = "#2a2a2a"
BORDER  = "#3a3a3a"
ACCENT  = "#ff0000"
ACCENT2 = "#cc0000"
TEXT    = "#ffffff"
MUTED   = "#888888"
SUCCESS = "#22c55e"
ERROR   = "#ef4444"


def _find_tool(name: str, extra_paths: list[str] = []) -> str | None:
    if hasattr(sys, "_MEIPASS"):
        bundled = os.path.join(sys._MEIPASS, "bin", name)
        if os.path.isfile(bundled):
            return bundled
    found = shutil.which(name)
    if found:
        return found
    for p in extra_paths:
        if os.path.isfile(p):
            return p
    return None


FFMPEG_PATH = _find_tool("ffmpeg", ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"])


# ── Signals & Worker ──────────────────────────────────────────────────────────

class _Signals(QObject):
    progress = pyqtSignal(float)
    status   = pyqtSignal(str)
    log_line = pyqtSignal(str)
    finished = pyqtSignal(bool)


class DownloadWorker(QThread):
    def __init__(self, url: str, fmt: str, save_dir: str):
        super().__init__()
        self.url      = url
        self.fmt      = fmt
        self.save_dir = save_dir
        self.signals  = _Signals()
        self._cancel  = threading.Event()

    def stop(self):
        self._cancel.set()

    def run(self):
        cancel  = self._cancel
        signals = self.signals

        def progress_hook(d):
            if cancel.is_set():
                raise yt_dlp.utils.DownloadCancelled("Cancelado por el usuario")
            status = d.get("status")
            if status == "downloading":
                total      = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
                downloaded = d.get("downloaded_bytes", 0)
                if total:
                    signals.progress.emit(downloaded / total * 100)
                eta = d.get("eta")
                if eta is not None:
                    signals.status.emit(f"Descargando…  ETA {eta}s")
            elif status == "finished":
                fname = d.get("filename", "")
                if fname:
                    signals.status.emit(f"Procesando: {os.path.basename(fname)}")

        class Logger:
            def debug(self, msg):
                if not msg.startswith("[debug]"):
                    signals.log_line.emit(msg)
            def warning(self, msg):
                signals.log_line.emit(f"[warn] {msg}")
            def error(self, msg):
                signals.log_line.emit(f"[error] {msg}")

        ydl_opts = {
            "format":                        self.fmt,
            "outtmpl":                       os.path.join(self.save_dir, "%(title)s.%(ext)s"),
            "merge_output_format":           "mp4",
            "concurrent_fragment_downloads": 8,
            "socket_timeout":                30,
            "no_warnings":                   False,
            "noprogress":                    False,
            "progress_hooks":                [progress_hook],
            "logger":                        Logger(),
            "geo_bypass":                    True,
            "nocheckcertificate":            True,
            "retries":                       3,
            "no_playlist_reverse":           True,
            # android: cliente más robusto sin requerir PO tokens ni cookies
            "extractor_args": {
                "youtube": {
                    "player_client": ["android"],
                }
            },
        }

        if FFMPEG_PATH:
            ydl_opts["ffmpeg_location"] = os.path.dirname(FFMPEG_PATH)

        if self.fmt == "bestaudio":
            ydl_opts["postprocessors"] = [{
                "key":              "FFmpegExtractAudio",
                "preferredcodec":   "mp3",
                "preferredquality": "0",
            }]

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])

            if not cancel.is_set():
                signals.progress.emit(100)
                signals.status.emit("✓ Descarga completada")
                signals.finished.emit(True)

        except yt_dlp.utils.DownloadCancelled:
            pass

        except Exception as exc:
            if not cancel.is_set():
                signals.status.emit(f"Error: {exc}")
                signals.log_line.emit(str(exc))
                signals.finished.emit(False)


# ── Main Window ───────────────────────────────────────────────────────────────

class YouTubeDownloader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Downloader")
        self.setFixedSize(WINDOW_WIDTH, WINDOW_HEIGHT)

        self.setStyleSheet(f"""
            QMainWindow   {{ background-color: {BG}; }}
            QWidget       {{ background-color: {BG}; color: {TEXT}; }}
            QLabel        {{ color: {TEXT}; }}
            QLineEdit     {{
                background-color: {SURFACE};
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 5px;
                padding: 10px 12px;
                font-size: 13px;
            }}
            QLineEdit:focus {{ border-color: {ACCENT}; }}
            QTextEdit     {{
                background-color: {SURFACE};
                color: {MUTED};
                border: 1px solid {BORDER};
                border-radius: 5px;
                font-family: Menlo;
                font-size: 10px;
                padding: 6px;
            }}
            QProgressBar  {{
                background-color: {SURFACE};
                border: none;
                border-radius: 4px;
            }}
            QProgressBar::chunk {{ background-color: {ACCENT}; border-radius: 4px; }}
            QRadioButton  {{ color: {TEXT}; spacing: 8px; font-size: 12px; }}
            QRadioButton::indicator          {{ width: 16px; height: 16px; border-radius: 8px;
                                               border: 2px solid {BORDER}; background: {SURFACE}; }}
            QRadioButton::indicator:checked  {{ background-color: {ACCENT}; border-color: {ACCENT}; }}
            QRadioButton::indicator:hover    {{ border-color: {ACCENT}; }}
        """)

        self.save_dir        = os.path.expanduser("~/Downloads")
        self.download_thread = None
        self.is_downloading  = False

        self._build_ui()
        self._check_deps()
        self._center()

    def _center(self):
        geo = QApplication.primaryScreen().geometry()
        self.move((geo.width() - WINDOW_WIDTH) // 2,
                  (geo.height() - WINDOW_HEIGHT) // 2)

    def _check_deps(self):
        missing = []
        try:
            import yt_dlp as _  # noqa: F401
        except ImportError:
            missing.append("yt-dlp  →  pip install yt-dlp")
        if not FFMPEG_PATH:
            missing.append("ffmpeg  →  brew install ffmpeg")
        if missing:
            QMessageBox.critical(
                self, "Dependencias faltantes",
                "Faltan dependencias:\n\n" + "\n".join(missing) +
                "\n\nInstálalas y reinicia la app.",
            )
            self.dl_btn.setEnabled(False)

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setSpacing(0)
        lay.setContentsMargins(28, 28, 28, 20)

        # Header
        title = QLabel("▶  YouTube Downloader")
        title.setFont(QFont("Helvetica Neue", 24, QFont.Bold))
        title.setStyleSheet(f"color: {ACCENT};")
        lay.addWidget(title)

        sub = QLabel("Descarga videos en máxima calidad, sin límite de duración.")
        sub.setFont(QFont("Helvetica Neue", 11))
        sub.setStyleSheet(f"color: {MUTED};")
        lay.addWidget(sub)
        lay.addSpacing(16)

        # URL
        self._sep(lay)
        self._label("URL del video o lista de reproducción", lay)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://youtube.com/watch?v=...")
        lay.addWidget(self.url_input)
        lay.addSpacing(4)
        lay.addWidget(self._ghost("Pegar desde portapapeles", self._paste_url))
        lay.addSpacing(4)

        # Calidad
        self._sep(lay)
        self._label("Calidad de video", lay)
        self.quality_group = QButtonGroup(self)
        qualities = [
            ("Máxima disponible (recomendado)", "bestvideo+bestaudio/best"),
            ("Hasta 4K  (2160p)",               "bestvideo[height<=2160]+bestaudio/best"),
            ("Hasta 1080p",                     "bestvideo[height<=1080]+bestaudio/best"),
            ("Hasta 720p",                      "bestvideo[height<=720]+bestaudio/best"),
            ("Solo audio  (MP3)",               "bestaudio"),
        ]
        for i, (label, value) in enumerate(qualities):
            rb = QRadioButton(label)
            rb.setFont(QFont("Helvetica Neue", 11))
            rb.quality_value = value
            if i == 0:
                rb.setChecked(True)
            self.quality_group.addButton(rb, i)
            lay.addWidget(rb)
            lay.addSpacing(2)

        # Destino
        self._sep(lay)
        self._label("Carpeta de destino", lay)
        dest_row = QHBoxLayout()
        self.dir_label = QLabel(self.save_dir)
        self.dir_label.setFont(QFont("Helvetica Neue", 10))
        self.dir_label.setStyleSheet(
            f"background-color: {SURFACE}; padding: 10px 12px; border-radius: 5px;")
        dest_row.addWidget(self.dir_label)
        choose_btn = QPushButton("Elegir…")
        choose_btn.setFont(QFont("Helvetica Neue", 10))
        choose_btn.setFixedWidth(90)
        choose_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {BORDER};
                color: {TEXT};
                border: none;
                border-radius: 5px;
                padding: 10px;
            }}
            QPushButton:hover {{ background-color: #4a4a4a; }}
            QPushButton:pressed {{ background-color: {ACCENT2}; }}
        """)
        choose_btn.clicked.connect(self._choose_dir)
        dest_row.addWidget(choose_btn)
        lay.addLayout(dest_row)

        # Botón descargar
        self._sep(lay)
        self.dl_btn = QPushButton("⬇  Descargar")
        self.dl_btn.setFont(QFont("Helvetica Neue", 14, QFont.Bold))
        self.dl_btn.setMinimumHeight(52)
        self._style_dl_btn(active=True)
        self.dl_btn.clicked.connect(self._toggle_download)
        lay.addWidget(self.dl_btn)
        lay.addSpacing(14)

        # Progreso
        pct_row = QHBoxLayout()
        pct_lbl = QLabel("Progreso")
        pct_lbl.setFont(QFont("Helvetica Neue", 10))
        pct_lbl.setStyleSheet(f"color: {MUTED};")
        pct_row.addWidget(pct_lbl)
        pct_row.addStretch()
        self.pct_label = QLabel("—")
        self.pct_label.setFont(QFont("Helvetica Neue", 10))
        pct_row.addWidget(self.pct_label)
        lay.addLayout(pct_row)
        lay.addSpacing(4)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        lay.addWidget(self.progress_bar)
        lay.addSpacing(8)

        self.status_lbl = QLabel("Listo para descargar")
        self.status_lbl.setFont(QFont("Helvetica Neue", 10))
        self.status_lbl.setStyleSheet(f"color: {MUTED};")
        self.status_lbl.setWordWrap(True)
        lay.addWidget(self.status_lbl)
        lay.addSpacing(4)

        self.log_toggle_btn = self._ghost("▸ Mostrar detalles", self._toggle_log)
        lay.addWidget(self.log_toggle_btn)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(100)
        self.log_text.hide()
        lay.addWidget(self.log_text)

        self._log_visible = False
        lay.addStretch()

    # ── UI helpers ────────────────────────────────────────────────────────────

    def _sep(self, lay):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color: {BORDER};")
        lay.addWidget(line)
        lay.addSpacing(12)

    def _label(self, text, lay):
        lbl = QLabel(text)
        lbl.setFont(QFont("Helvetica Neue", 11))
        lbl.setStyleSheet(f"color: {MUTED};")
        lay.addWidget(lbl)
        lay.addSpacing(4)

    def _ghost(self, text, slot):
        btn = QPushButton(text)
        btn.setFont(QFont("Helvetica Neue", 10))
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {MUTED};
                border: none;
                padding: 3px 0;
                text-align: left;
            }}
            QPushButton:hover {{ color: {TEXT}; }}
        """)
        btn.clicked.connect(slot)
        return btn

    def _style_dl_btn(self, active: bool):
        if active:
            self.dl_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {ACCENT};
                    color: white;
                    border: none;
                    border-radius: 6px;
                }}
                QPushButton:hover   {{ background-color: {ACCENT2}; }}
                QPushButton:pressed {{ background-color: #bb0000; }}
                QPushButton:disabled {{ background-color: {BORDER}; color: {MUTED}; }}
            """)
        else:
            self.dl_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {BORDER};
                    color: {TEXT};
                    border: none;
                    border-radius: 6px;
                }}
                QPushButton:hover {{ background-color: #4a4a4a; }}
            """)

    # ── Actions ───────────────────────────────────────────────────────────────

    def _paste_url(self):
        self.url_input.setText(QApplication.clipboard().text().strip())

    def _choose_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Elegir carpeta", self.save_dir)
        if d:
            self.save_dir = d
            self.dir_label.setText(d)

    def _toggle_log(self):
        self._log_visible = not self._log_visible
        if self._log_visible:
            self.log_text.show()
            self.log_toggle_btn.setText("▾ Ocultar detalles")
        else:
            self.log_text.hide()
            self.log_toggle_btn.setText("▸ Mostrar detalles")

    def _toggle_download(self):
        if self.is_downloading:
            self._cancel()
        else:
            self._start()

    def _start(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "URL vacía", "Pega la URL del video primero.")
            return

        fmt = self.quality_group.checkedButton().quality_value

        self.is_downloading = True
        self.dl_btn.setText("✕  Cancelar")
        self._style_dl_btn(active=False)
        self.progress_bar.setValue(0)
        self.pct_label.setText("0%")
        self.pct_label.setStyleSheet(f"color: {TEXT};")
        self.status_lbl.setText("Iniciando descarga…")
        self.status_lbl.setStyleSheet(f"color: {MUTED};")
        self.log_text.clear()

        self.download_thread = DownloadWorker(url, fmt, self.save_dir)
        self.download_thread.signals.progress.connect(self._on_progress)
        self.download_thread.signals.status.connect(self._on_status)
        self.download_thread.signals.log_line.connect(self._on_log)
        self.download_thread.signals.finished.connect(self._on_finished)
        self.download_thread.start()

    def _cancel(self):
        if self.download_thread:
            self.download_thread.stop()
        self.is_downloading = False
        self.dl_btn.setText("⬇  Descargar")
        self._style_dl_btn(active=True)
        self.progress_bar.setValue(0)
        self.pct_label.setText("—")
        self.status_lbl.setText("Descarga cancelada.")
        self.status_lbl.setStyleSheet(f"color: {MUTED};")

    # ── Slots ─────────────────────────────────────────────────────────────────

    def _on_progress(self, value: float):
        self.progress_bar.setValue(int(value))
        self.pct_label.setText(f"{int(value)}%")

    def _on_status(self, text: str):
        self.status_lbl.setText(text)

    def _on_log(self, line: str):
        self.log_text.append(line)

    def _on_finished(self, success: bool):
        self.is_downloading = False
        self.dl_btn.setText("⬇  Descargar")
        self._style_dl_btn(active=True)
        if success:
            self.progress_bar.setValue(100)
            self.pct_label.setText("100%")
            self.pct_label.setStyleSheet(f"color: {SUCCESS};")
            self.status_lbl.setText("✓ Descarga completada")
            self.status_lbl.setStyleSheet(f"color: {SUCCESS};")
        else:
            self.progress_bar.setValue(0)
            self.pct_label.setText("—")
            self.status_lbl.setText("✗ Error durante la descarga. Revisa los detalles.")
            self.status_lbl.setStyleSheet(f"color: {ERROR};")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("YouTube Downloader")
    window = YouTubeDownloader()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
