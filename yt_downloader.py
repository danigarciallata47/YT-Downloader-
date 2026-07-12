#!/usr/bin/env python3
"""
YouTube Downloader — Cross-platform Desktop App (Windows & macOS)
Requires: yt-dlp, ffmpeg
  Windows: pip install yt-dlp  &&  winget install ffmpeg
  macOS:   pip3 install yt-dlp &&  brew install ffmpeg
"""

import os
import platform
os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import subprocess
import sys
import re
import glob
import shutil

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"


def find_ffmpeg():
    path = shutil.which("ffmpeg")
    if path:
        return path

    if _OS == "Windows":
        patterns = [
            os.path.expanduser(r"~\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe"),
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            r"C:\ffmpeg\bin\ffmpeg.exe",
        ]
        for pattern in patterns:
            matches = glob.glob(pattern)
            if matches:
                return matches[0]

    elif _OS == "Darwin":
        for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
            if os.path.isfile(p):
                return p

    return None


FFMPEG_PATH = find_ffmpeg()


# ── Paleta ────────────────────────────────────────────────────────────────────
BG        = "#0f0f0f"
SURFACE   = "#1a1a1a"
BORDER    = "#2a2a2a"
ACCENT    = "#ff0000"
ACCENT2   = "#cc0000"
TEXT      = "#f0f0f0"
MUTED     = "#888888"
SUCCESS   = "#22c55e"
ERROR_COL = "#ef4444"

# ── Tipografía según SO ───────────────────────────────────────────────────────
if _OS == "Darwin":
    _SANS = "SF Pro Display"
    _MONO = "SF Mono"
else:
    _SANS = "Segoe UI"
    _MONO = "Consolas"

FONT_BODY  = (_SANS, 13)
FONT_SM    = (_SANS, 11)
FONT_MONO  = (_MONO, 11)
FONT_BIG   = (_SANS, 22, "bold")
FONT_TITLE = (_SANS, 15, "bold")
FONT_ICON  = (_SANS, 28)


def _ffmpeg_install_hint():
    if _OS == "Darwin":
        return "ffmpeg  →  brew install ffmpeg"
    return "ffmpeg  →  winget install ffmpeg"


def check_dependencies():
    missing = []
    try:
        subprocess.run([sys.executable, "-m", "yt_dlp", "--version"],
                       capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        missing.append("yt-dlp  →  pip install yt-dlp")
    if not FFMPEG_PATH:
        missing.append(_ffmpeg_install_hint())
    return missing


class YTDownloader(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Downloader")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.geometry("700x720")

        self.save_dir     = tk.StringVar(value=os.path.expanduser("~/Downloads"))
        self.url_var      = tk.StringVar()
        self.format_var   = tk.StringVar(value="best")
        self.status_var   = tk.StringVar(value="Listo para descargar")
        self.progress_val = tk.DoubleVar(value=0)
        self.is_downloading = False
        self.process = None
        self._watchdog = None

        self._build_ui()
        self._check_deps_on_start()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        pad = dict(padx=28)

        # Header
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=28, pady=(28, 0))
        tk.Label(hdr, text="▶", font=FONT_ICON, fg=ACCENT, bg=BG).pack(side="left")
        tk.Label(hdr, text="  YouTube Downloader", font=FONT_BIG, fg=TEXT, bg=BG).pack(side="left", pady=4)

        tk.Label(self, text="Descarga videos a máxima resolución, sin límite de duración.",
                 font=FONT_SM, fg=MUTED, bg=BG).pack(anchor="w", **pad, pady=(4, 20))

        self._sep()

        # URL
        self._section("URL del video o lista de reproducción")
        url_frame = tk.Frame(self, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        url_frame.pack(fill="x", **pad, pady=(6, 0))
        self.url_entry = tk.Entry(url_frame, textvariable=self.url_var,
                                  font=FONT_BODY, bg=SURFACE, fg=TEXT,
                                  insertbackground=TEXT, relief="flat",
                                  highlightthickness=0, bd=10)
        self.url_entry.pack(fill="x")
        self.url_entry.bind("<FocusIn>",  lambda _: url_frame.configure(highlightbackground=ACCENT))
        self.url_entry.bind("<FocusOut>", lambda _: url_frame.configure(highlightbackground=BORDER))

        tk.Button(self, text="Pegar desde portapapeles",
                  font=FONT_SM, fg=MUTED, bg=BG,
                  relief="flat", bd=0, cursor="hand2",
                  activeforeground=TEXT, activebackground=BG,
                  command=self._paste_url).pack(anchor="w", padx=28, pady=(4, 0))

        self._sep()

        # Calidad
        self._section("Calidad de video")
        q_frame = tk.Frame(self, bg=BG)
        q_frame.pack(fill="x", **pad, pady=(6, 0))

        qualities = [
            ("Máxima disponible (recomendado)", "best"),
            ("Hasta 4K (2160p)",  "bestvideo[height<=2160]+bestaudio/best"),
            ("Hasta 1080p",       "bestvideo[height<=1080]+bestaudio/best"),
            ("Hasta 720p",        "bestvideo[height<=720]+bestaudio/best"),
            ("Solo audio (MP3)",  "bestaudio"),
        ]
        for i, (label, val) in enumerate(qualities):
            tk.Radiobutton(q_frame, text=label, variable=self.format_var,
                           value=val, font=FONT_SM, fg=TEXT, bg=BG,
                           selectcolor=BG, activeforeground=TEXT,
                           activebackground=BG, indicatoron=True,
                           cursor="hand2").grid(row=i // 2, column=i % 2,
                                                sticky="w", pady=2, padx=(0, 30))

        self._sep()

        # Destino
        self._section("Carpeta de destino")
        dest_frame = tk.Frame(self, bg=BG)
        dest_frame.pack(fill="x", **pad, pady=(6, 0))

        dir_box = tk.Frame(dest_frame, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        dir_box.pack(side="left", fill="x", expand=True)
        tk.Label(dir_box, textvariable=self.save_dir, font=FONT_SM, fg=TEXT,
                 bg=SURFACE, anchor="w", padx=10, pady=8).pack(fill="x")

        tk.Button(dest_frame, text="  Elegir…  ",
                  font=FONT_SM, fg=TEXT, bg=BORDER,
                  relief="flat", bd=0, cursor="hand2",
                  activeforeground=TEXT, activebackground=ACCENT2,
                  padx=12, pady=8,
                  command=self._choose_dir).pack(side="left", padx=(8, 0))

        self._sep()

        # Botón descarga
        self.dl_btn = tk.Button(self, text="  ↓  Descargar  ",
                                font=FONT_TITLE, fg="white", bg=ACCENT,
                                relief="flat", bd=0, cursor="hand2",
                                activeforeground="white", activebackground=ACCENT2,
                                padx=24, pady=14,
                                command=self._toggle_download)
        self.dl_btn.pack(pady=(4, 0))

        # Progreso
        prog_frame = tk.Frame(self, bg=BG)
        prog_frame.pack(fill="x", padx=28, pady=(16, 0))

        prog_header = tk.Frame(prog_frame, bg=BG)
        prog_header.pack(fill="x", pady=(0, 6))
        tk.Label(prog_header, text="Progreso", font=FONT_SM, fg=MUTED, bg=BG).pack(side="left")
        self.pct_lbl = tk.Label(prog_header, text="", font=FONT_SM, fg=TEXT, bg=BG)
        self.pct_lbl.pack(side="right")

        style = ttk.Style(self)
        style.theme_use("default")
        style.configure("red.Horizontal.TProgressbar",
                        troughcolor=SURFACE, background=ACCENT,
                        bordercolor=SURFACE, lightcolor=ACCENT,
                        darkcolor=ACCENT2, thickness=18)
        self.progress_bar = ttk.Progressbar(prog_frame, variable=self.progress_val,
                                            maximum=100, mode="determinate",
                                            style="red.Horizontal.TProgressbar")
        self.progress_bar.pack(fill="x")

        # Status
        self.status_lbl = tk.Label(self, textvariable=self.status_var,
                                   font=FONT_SM, fg=MUTED, bg=BG, anchor="w")
        self.status_lbl.pack(anchor="w", padx=28, pady=(6, 0))

        # Log colapsable
        log_toggle = tk.Button(self, text="▸ Mostrar detalles",
                               font=FONT_SM, fg=MUTED, bg=BG,
                               relief="flat", bd=0, cursor="hand2",
                               activeforeground=TEXT, activebackground=BG,
                               command=self._toggle_log)
        log_toggle.pack(anchor="w", padx=28, pady=(8, 0))
        self._log_btn = log_toggle
        self._log_visible = False

        self._log_frame = tk.Frame(self, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        self.log_text = tk.Text(self._log_frame, font=FONT_MONO, fg=MUTED,
                                bg=SURFACE, relief="flat", height=6,
                                state="disabled", bd=8, wrap="char",
                                insertbackground=TEXT)
        self.log_text.pack(fill="both")

    def _sep(self):
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", padx=28, pady=14)

    def _section(self, text):
        tk.Label(self, text=text, font=FONT_SM, fg=MUTED, bg=BG).pack(
            anchor="w", padx=28, pady=(0, 2))

    # ── Acciones ──────────────────────────────────────────────────────────────

    def _check_deps_on_start(self):
        missing = check_dependencies()
        if missing:
            msg = ("Faltan dependencias necesarias:\n\n" +
                   "\n".join(missing) +
                   "\n\nInstálalas y reinicia la app.")
            messagebox.showerror("Dependencias faltantes", msg)
            self.dl_btn.configure(state="disabled", bg=BORDER)

    def _paste_url(self):
        try:
            self.url_var.set(self.clipboard_get().strip())
        except tk.TclError:
            pass

    def _choose_dir(self):
        d = filedialog.askdirectory(initialdir=self.save_dir.get(),
                                    title="Elegir carpeta de destino")
        if d:
            self.save_dir.set(d)

    def _toggle_log(self):
        self._log_visible = not self._log_visible
        if self._log_visible:
            self._log_frame.pack(fill="x", padx=28, pady=(4, 12))
            self._log_btn.configure(text="▾ Ocultar detalles")
        else:
            self._log_frame.pack_forget()
            self._log_btn.configure(text="▸ Mostrar detalles")

    def _toggle_download(self):
        if self.is_downloading:
            self._cancel()
        else:
            self._start_download()

    def _start_download(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("URL vacía", "Pega la URL del video primero.")
            return

        self.is_downloading = True
        self.dl_btn.configure(text="  ✕  Cancelar  ", bg=BORDER)
        self.progress_val.set(0)
        self.pct_lbl.configure(text="0%", fg=TEXT)
        self._set_status("Iniciando descarga…", MUTED)
        self._clear_log()

        threading.Thread(target=self._download_worker, args=(url,), daemon=True).start()

    def _cancel(self):
        self._stop_watchdog()
        if self.process:
            self.process.terminate()
        self._finish_download(cancelled=True)

    # ── Watchdog ──────────────────────────────────────────────────────────────

    _WATCHDOG_TIMEOUT = 60  # segundos sin actividad para abortar

    def _reset_watchdog(self):
        if self._watchdog:
            self._watchdog.cancel()
        self._watchdog = threading.Timer(self._WATCHDOG_TIMEOUT, self._on_timeout)
        self._watchdog.daemon = True
        self._watchdog.start()

    def _stop_watchdog(self):
        if self._watchdog:
            self._watchdog.cancel()
            self._watchdog = None

    def _on_timeout(self):
        if not self.is_downloading:
            return
        if self.process:
            self.process.terminate()
        self.after(0, self._set_status,
                   f"Sin actividad {self._WATCHDOG_TIMEOUT}s — descarga cancelada.", ERROR_COL)
        self.after(0, self._finish_download, False, True)

    # ── Worker ────────────────────────────────────────────────────────────────

    def _download_worker(self, url):
        fmt      = self.format_var.get()
        out_tmpl = os.path.join(self.save_dir.get(), "%(title)s.%(ext)s")

        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--format", fmt,
            "--output", out_tmpl,
            "--no-playlist-reverse",
            "--newline",
            "--no-warnings",
            "--merge-output-format", "mp4",
            "--concurrent-fragments", "8",
            "--socket-timeout", "30",
            "--extractor-args", "youtube:player_client=web,client=web",
            "--add-headers", "User-Agent:Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "--geo-bypass",
            "--no-check-certificate",
            "--prefer-free-formats",
        ]
        if FFMPEG_PATH:
            cmd += ["--ffmpeg-location", os.path.dirname(FFMPEG_PATH)]
        if fmt == "bestaudio":
            cmd += ["--extract-audio", "--audio-format", "mp3", "--audio-quality", "0"]
        cmd.append(url)

        try:
            self.process = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, encoding='utf-8', errors='replace'
            )
            self._reset_watchdog()
            for line in self.process.stdout:
                line = line.rstrip()
                if line:
                    self._reset_watchdog()
                    self._log(line)
                    self._parse_progress(line)

            self._stop_watchdog()
            self.process.wait()
            if self.process.returncode == 0:
                self.after(0, self._finish_download, False)
            elif self.is_downloading:
                self.after(0, self._finish_download, False, True)

        except Exception as e:
            self._stop_watchdog()
            self.after(0, lambda: self._set_status(f"Error: {e}", ERROR_COL))
            self.after(0, self._finish_download, False, True)

    def _parse_progress(self, line):
        m = re.search(r'\[download\]\s+([\d.]+)%.*?ETA\s+(\S+)', line)
        if m:
            pct = float(m.group(1))
            eta = m.group(2)
            self.after(0, self.progress_val.set, pct)
            self.after(0, self.pct_lbl.configure, {"text": f"{pct:.1f}%"})
            self.after(0, self._set_status, f"Descargando…  —  ETA {eta}", MUTED)
            return

        if "[Merger]" in line or "[ffmpeg]" in line:
            self.after(0, self._set_status, "Combinando audio y video…", MUTED)
            self.after(0, self.progress_val.set, 99)
            self.after(0, self.pct_lbl.configure, {"text": "99%"})

        m2 = re.search(r'Destination:\s+(.+)', line)
        if m2:
            self.after(0, self._set_status,
                       f"Guardando: {os.path.basename(m2.group(1))}", MUTED)

    def _finish_download(self, cancelled=False, error=False):
        self.is_downloading = False
        self.process = None
        self.dl_btn.configure(text="  ↓  Descargar  ", bg=ACCENT)

        if cancelled:
            self.progress_val.set(0)
            self.pct_lbl.configure(text="")
            self._set_status("Descarga cancelada.", MUTED)
        elif error:
            self.progress_val.set(0)
            self.pct_lbl.configure(text="")
            self._set_status("Error durante la descarga. Revisa los detalles.", ERROR_COL)
        else:
            self.progress_val.set(100)
            self.pct_lbl.configure(text="100%", fg=SUCCESS)
            self._set_status("✓ Descarga completada.", SUCCESS)
            self.status_lbl.configure(fg=SUCCESS)

    def _set_status(self, text, color=MUTED):
        self.status_var.set(text)
        self.status_lbl.configure(fg=color)

    def _log(self, line):
        self.after(0, self._append_log, line)

    def _append_log(self, line):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", line + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")


if __name__ == "__main__":
    app = YTDownloader()
    app.mainloop()
