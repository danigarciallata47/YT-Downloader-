#!/usr/bin/env python3
"""
YouTube Downloader para macOS con PyQt5
Requisitos: yt-dlp, ffmpeg, PyQt5
"""

import sys
import os
import subprocess
import shutil
import re
import threading
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QRadioButton, QButtonGroup,
    QProgressBar, QTextEdit, QFileDialog, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QThread, QSize
from PyQt5.QtGui import QFont, QColor, QPixmap, QIcon
from pathlib import Path


# ── Configuración ─────────────────────────────────────────────────────────
WINDOW_WIDTH = 650
WINDOW_HEIGHT = 850

BG_COLOR = "#1a1a1a"
ACCENT_COLOR = "#ff0000"
TEXT_COLOR = "#ffffff"
MUTED_COLOR = "#888888"
SUCCESS_COLOR = "#22c55e"
ERROR_COLOR = "#ef4444"


class DownloadSignals(QObject):
    """Señales para la descarga"""
    progress = pyqtSignal(float)
    status = pyqtSignal(str)
    log_line = pyqtSignal(str)
    finished = pyqtSignal(bool)  # True = éxito, False = error


class DownloadWorker(QThread):
    """Thread para descargar sin bloquear UI"""
    signals = DownloadSignals()
    
    def __init__(self, url, format_choice, save_dir, ffmpeg_path):
        super().__init__()
        self.url = url
        self.format_choice = format_choice
        self.save_dir = save_dir
        self.ffmpeg_path = ffmpeg_path
        self.process = None
    
    def run(self):
        """Ejecuta la descarga"""
        try:
            self.signals.status.emit("Iniciando descarga...")
            
            fmt = self.format_choice
            out_template = os.path.join(self.save_dir, "%(title)s.%(ext)s")
            
            # Comando con opciones anti-bloqueo YouTube
            cmd = [
                sys.executable, "-m", "yt_dlp",
                "--format", fmt,
                "--output", out_template,
                "--no-playlist-reverse",
                "--newline",
                "--no-warnings",
                "--merge-output-format", "mp4",
                "--concurrent-fragments", "8",
                "--socket-timeout", "30",
                "--extractor-args", "youtube:player_client=android_vr,ios",
                "--retries", "3",
            ]
            
            if self.ffmpeg_path:
                cmd += ["--ffmpeg-location", os.path.dirname(self.ffmpeg_path)]
            
            if fmt == "bestaudio":
                cmd += ["--extract-audio", "--audio-format", "mp3", "--audio-quality", "0"]
            
            cmd.append(self.url)
            
            self.process = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, encoding='utf-8', errors='replace'
            )
            
            for line in self.process.stdout:
                line = line.rstrip()
                if line:
                    self.signals.log_line.emit(line)
                    self._parse_progress(line)
            
            self.process.wait()
            
            if self.process.returncode == 0:
                self.signals.status.emit("✓ Descarga completada")
                self.signals.progress.emit(100)
                self.signals.finished.emit(True)
            else:
                self.signals.status.emit("✗ Error en descarga (revisa detalles)")
                self.signals.finished.emit(False)
        
        except Exception as e:
            self.signals.status.emit(f"Error: {str(e)}")
            self.signals.finished.emit(False)
    
    def _parse_progress(self, line):
        """Extrae progreso de yt-dlp"""
        m = re.search(r'\[download\]\s+([\d.]+)%', line)
        if m:
            pct = float(m.group(1))
            self.signals.progress.emit(pct)
            
            if "ETA" in line:
                eta_match = re.search(r'ETA\s+(\S+)', line)
                if eta_match:
                    self.signals.status.emit(f"Descargando... ETA {eta_match.group(1)}")
        
        if "[Merger]" in line or "[ffmpeg]" in line:
            self.signals.status.emit("Combinando audio y video...")
            self.signals.progress.emit(99)
        
        if "Destination:" in line:
            match = re.search(r'Destination:\s+(.+)', line)
            if match:
                filename = os.path.basename(match.group(1))
                self.signals.status.emit(f"Guardando: {filename}")
    
    def stop(self):
        """Detiene la descarga"""
        if self.process:
            self.process.terminate()


def find_ffmpeg():
    """Busca ffmpeg en el sistema"""
    path = shutil.which("ffmpeg")
    if path:
        return path
    
    for p in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"]:
        if os.path.isfile(p):
            return p
    return None


def check_yt_dlp():
    """Verifica si yt-dlp está instalado"""
    try:
        subprocess.run([sys.executable, "-m", "yt_dlp", "--version"],
                      capture_output=True, check=True)
        return True
    except:
        return False


class YouTubeDownloaderMac(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Downloader")
        self.setGeometry(100, 100, WINDOW_WIDTH, WINDOW_HEIGHT)
        
        # Colores
        self.setStyleSheet(f"""
            QMainWindow {{ background-color: {BG_COLOR}; }}
            QLabel {{ color: {TEXT_COLOR}; }}
            QPushButton {{ color: {TEXT_COLOR}; }}
            QLineEdit {{ background-color: #2a2a2a; color: {TEXT_COLOR}; border: 1px solid #3a3a3a; padding: 8px; }}
            QTextEdit {{ background-color: #2a2a2a; color: {MUTED_COLOR}; border: 1px solid #3a3a3a; }}
            QProgressBar {{ background-color: #2a2a2a; border: 1px solid #3a3a3a; }}
        """)
        
        self.ffmpeg_path = find_ffmpeg()
        self.save_dir = os.path.expanduser("~/Downloads")
        self.download_thread = None
        self.is_downloading = False
        
        self._build_ui()
        self._check_dependencies()
        
        # Centrar ventana
        screen = QApplication.primaryScreen()
        screen_geometry = screen.geometry()
        x = (screen_geometry.width() - WINDOW_WIDTH) // 2
        y = (screen_geometry.height() - WINDOW_HEIGHT) // 2
        self.move(x, y)
    
    def _build_ui(self):
        """Construye la interfaz"""
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(25, 25, 25, 25)
        
        # HEADER
        title_font = QFont("Helvetica", 24, QFont.Bold)
        title = QLabel("▶ YouTube Downloader")
        title.setFont(title_font)
        title.setStyleSheet(f"color: {ACCENT_COLOR};")
        main_layout.addWidget(title)
        
        subtitle = QLabel("Descarga videos en máxima calidad")
        subtitle.setFont(QFont("Helvetica", 11))
        subtitle.setStyleSheet(f"color: {MUTED_COLOR};")
        main_layout.addWidget(subtitle)
        
        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setLineWidth(1)
        sep.setStyleSheet(f"background-color: #3a3a3a;")
        main_layout.addWidget(sep)
        
        # URL
        url_label = QLabel("URL del video o lista")
        url_label.setFont(QFont("Helvetica", 11))
        url_label.setStyleSheet(f"color: {MUTED_COLOR};")
        main_layout.addWidget(url_label)
        
        self.url_input = QLineEdit()
        self.url_input.setFont(QFont("Helvetica", 12))
        self.url_input.setPlaceholderText("Pega aquí la URL...")
        main_layout.addWidget(self.url_input)
        
        # Botón pegar
        paste_btn = QPushButton("📋 Pegar desde portapapeles")
        paste_btn.setFont(QFont("Helvetica", 10))
        paste_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {MUTED_COLOR};
                border: none;
                padding: 5px;
            }}
            QPushButton:hover {{ color: {TEXT_COLOR}; }}
        """)
        paste_btn.clicked.connect(self._paste_url)
        main_layout.addWidget(paste_btn)
        
        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setLineWidth(1)
        sep.setStyleSheet(f"background-color: #3a3a3a;")
        main_layout.addWidget(sep)
        
        # CALIDAD
        quality_label = QLabel("Calidad de video")
        quality_label.setFont(QFont("Helvetica", 11))
        quality_label.setStyleSheet(f"color: {MUTED_COLOR};")
        main_layout.addWidget(quality_label)
        
        self.quality_group = QButtonGroup()
        qualities = [
            ("Máxima disponible (recomendado)", "bestvideo+bestaudio/best"),
            ("Hasta 4K (2160p)", "bestvideo[height<=2160]+bestaudio/best"),
            ("Hasta 1080p", "bestvideo[height<=1080]+bestaudio/best"),
            ("Hasta 720p", "bestvideo[height<=720]+bestaudio/best"),
            ("Solo audio (MP3)", "bestaudio"),
        ]
        
        for i, (label, value) in enumerate(qualities):
            radio = QRadioButton(label)
            radio.setFont(QFont("Helvetica", 11))
            radio.setStyleSheet(f"color: {TEXT_COLOR};")
            if i == 0:
                radio.setChecked(True)
            self.quality_group.addButton(radio, i)
            self.quality_group.setProperty(f"value_{i}", value)
            radio.quality_value = value
            main_layout.addWidget(radio)
        
        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setLineWidth(1)
        sep.setStyleSheet(f"background-color: #3a3a3a;")
        main_layout.addWidget(sep)
        
        # CARPETA DESTINO
        dest_label = QLabel("Guardar en")
        dest_label.setFont(QFont("Helvetica", 11))
        dest_label.setStyleSheet(f"color: {MUTED_COLOR};")
        main_layout.addWidget(dest_label)
        
        dest_layout = QHBoxLayout()
        self.dir_label = QLabel(self.save_dir)
        self.dir_label.setFont(QFont("Helvetica", 10))
        self.dir_label.setStyleSheet(f"background-color: #2a2a2a; padding: 8px; border-radius: 4px;")
        dest_layout.addWidget(self.dir_label)
        
        choose_btn = QPushButton("📁 Elegir")
        choose_btn.setFont(QFont("Helvetica", 10))
        choose_btn.setMaximumWidth(100)
        choose_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #3a3a3a;
                color: {TEXT_COLOR};
                border: none;
                padding: 8px;
                border-radius: 4px;
            }}
            QPushButton:hover {{ background-color: #4a4a4a; }}
        """)
        choose_btn.clicked.connect(self._choose_dir)
        dest_layout.addWidget(choose_btn)
        main_layout.addLayout(dest_layout)
        
        # BOTÓN DESCARGAR
        self.download_btn = QPushButton("⬇ Descargar")
        self.download_btn.setFont(QFont("Helvetica", 14, QFont.Bold))
        self.download_btn.setMinimumHeight(50)
        self.download_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {ACCENT_COLOR};
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: #cc0000; }}
            QPushButton:pressed {{ background-color: #bb0000; }}
        """)
        self.download_btn.clicked.connect(self._toggle_download)
        main_layout.addWidget(self.download_btn)
        
        # PROGRESO
        progress_header = QHBoxLayout()
        prog_label = QLabel("Progreso")
        prog_label.setFont(QFont("Helvetica", 10))
        prog_label.setStyleSheet(f"color: {MUTED_COLOR};")
        progress_header.addWidget(prog_label)
        
        self.percent_label = QLabel("0%")
        self.percent_label.setFont(QFont("Helvetica", 10))
        self.percent_label.setStyleSheet(f"color: {TEXT_COLOR};")
        progress_header.addStretch()
        progress_header.addWidget(self.percent_label)
        main_layout.addLayout(progress_header)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimumHeight(8)
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                border: none;
                background-color: #2a2a2a;
            }}
            QProgressBar::chunk {{
                background-color: {ACCENT_COLOR};
            }}
        """)
        main_layout.addWidget(self.progress_bar)
        
        # ESTADO
        self.status_label = QLabel("Listo")
        self.status_label.setFont(QFont("Helvetica", 10))
        self.status_label.setStyleSheet(f"color: {MUTED_COLOR};")
        self.status_label.setWordWrap(True)
        main_layout.addWidget(self.status_label)
        
        # LOG
        log_btn = QPushButton("▸ Ver detalles")
        log_btn.setFont(QFont("Helvetica", 10))
        log_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {MUTED_COLOR};
                border: none;
                padding: 5px;
                text-align: left;
            }}
            QPushButton:hover {{ color: {TEXT_COLOR}; }}
        """)
        log_btn.clicked.connect(self._toggle_log)
        self.log_btn = log_btn
        main_layout.addWidget(log_btn)
        
        self.log_text = QTextEdit()
        self.log_text.setFont(QFont("Monaco", 9))
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(120)
        self.log_text.hide()
        main_layout.addWidget(self.log_text)
        
        main_layout.addStretch()
        
        central.setLayout(main_layout)
        self.log_visible = False
    
    def _check_dependencies(self):
        """Verifica dependencias"""
        if not check_yt_dlp():
            QMessageBox.critical(self, "Error",
                "yt-dlp no está instalado.\n\nEjecuta: pip3 install yt-dlp")
            self.download_btn.setEnabled(False)
        if not self.ffmpeg_path:
            QMessageBox.warning(self, "Aviso",
                "ffmpeg no está instalado.\n\nEjecuta: brew install ffmpeg")
    
    def _paste_url(self):
        """Pega URL desde portapapeles"""
        clipboard = QApplication.clipboard()
        self.url_input.setText(clipboard.text().strip())
    
    def _choose_dir(self):
        """Elige carpeta destino"""
        d = QFileDialog.getExistingDirectory(self, "Elegir carpeta", self.save_dir)
        if d:
            self.save_dir = d
            self.dir_label.setText(d)
    
    def _toggle_log(self):
        """Muestra/oculta log"""
        self.log_visible = not self.log_visible
        if self.log_visible:
            self.log_text.show()
            self.log_btn.setText("▾ Ocultar detalles")
        else:
            self.log_text.hide()
            self.log_btn.setText("▸ Ver detalles")
    
    def _toggle_download(self):
        """Inicia/cancela descarga"""
        if self.is_downloading:
            self._cancel()
        else:
            self._start()
    
    def _start(self):
        """Inicia descarga"""
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "URL vacía", "Pega una URL primero")
            return
        
        # Obtener calidad seleccionada
        selected_btn = self.quality_group.checkedButton()
        fmt = selected_btn.quality_value
        
        self.is_downloading = True
        self.download_btn.setText("✕ Cancelar")
        self.download_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #3a3a3a;
                color: {TEXT_COLOR};
                border: none;
                border-radius: 6px;
            }}
        """)
        self.progress_bar.setValue(0)
        self.percent_label.setText("0%")
        self.status_label.setText("Iniciando...")
        self.log_text.clear()
        
        # Thread de descarga
        self.download_thread = DownloadWorker(url, fmt, self.save_dir, self.ffmpeg_path)
        self.download_thread.signals.progress.connect(self._on_progress)
        self.download_thread.signals.status.connect(self._on_status)
        self.download_thread.signals.log_line.connect(self._on_log_line)
        self.download_thread.signals.finished.connect(self._on_finished)
        self.download_thread.start()
    
    def _cancel(self):
        """Cancela descarga"""
        if self.download_thread:
            self.download_thread.stop()
            self.download_thread.wait()
        self.is_downloading = False
        self.download_btn.setText("⬇ Descargar")
        self.download_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {ACCENT_COLOR};
                color: white;
                border: none;
                border-radius: 6px;
            }}
            QPushButton:hover {{ background-color: #cc0000; }}
        """)
        self.status_label.setText("Cancelada")
        self.progress_bar.setValue(0)
    
    def _on_progress(self, value):
        """Actualiza barra de progreso"""
        self.progress_bar.setValue(int(value))
        self.percent_label.setText(f"{int(value)}%")
    
    def _on_status(self, text):
        """Actualiza estado"""
        self.status_label.setText(text)
    
    def _on_log_line(self, line):
        """Agrega línea al log"""
        self.log_text.append(line)
    
    def _on_finished(self, success):
        """Finaliza descarga"""
        self.is_downloading = False
        self.download_btn.setText("⬇ Descargar")
        self.download_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {ACCENT_COLOR};
                color: white;
                border: none;
                border-radius: 6px;
            }}
            QPushButton:hover {{ background-color: #cc0000; }}
        """)
        
        if success:
            self.progress_bar.setValue(100)
            self.percent_label.setText("100%")
            self.status_label.setText("✓ Descarga completada")
            self.status_label.setStyleSheet(f"color: {SUCCESS_COLOR};")
        else:
            self.progress_bar.setValue(0)
            self.status_label.setText("✗ Error en descarga")
            self.status_label.setStyleSheet(f"color: {ERROR_COLOR};")


def main():
    app = QApplication(sys.argv)
    window = YouTubeDownloaderMac()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
