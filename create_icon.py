#!/usr/bin/env python3
"""
Genera icon.icns para el .app de YouTube Downloader.
Requiere: pip install Pillow
Uso: python3 create_icon.py
"""

import os
import subprocess
import struct
import shutil
import tempfile

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False


def draw_icon(size: int) -> "Image.Image":
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d   = ImageDraw.Draw(img)

    # Fondo rojo redondeado
    margin = size // 8
    r      = size // 5
    box    = [margin, margin, size - margin, size - margin]

    # Simular bordes redondeados dibujando elipses en las esquinas
    d.rectangle(box, fill=(220, 0, 0, 255))
    for cx, cy in [(box[0] + r, box[1] + r), (box[2] - r, box[1] + r),
                   (box[0] + r, box[3] - r), (box[2] - r, box[3] - r)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(220, 0, 0, 255))
    d.rectangle([box[0] + r, box[1], box[2] - r, box[3]], fill=(220, 0, 0, 255))
    d.rectangle([box[0], box[1] + r, box[2], box[3] - r], fill=(220, 0, 0, 255))

    # Triángulo de play blanco centrado
    cx   = size // 2
    cy   = size // 2
    half = size // 4
    triangle = [
        (cx - half // 2, cy - half),
        (cx - half // 2, cy + half),
        (cx + half,      cy),
    ]
    d.polygon(triangle, fill=(255, 255, 255, 255))
    return img


def make_iconset(dest_dir: str):
    sizes = [16, 32, 64, 128, 256, 512, 1024]
    for s in sizes:
        img = draw_icon(s)
        img.save(os.path.join(dest_dir, f"icon_{s}x{s}.png"))
        if s <= 512:
            img2 = draw_icon(s * 2)
            img2.save(os.path.join(dest_dir, f"icon_{s}x{s}@2x.png"))


def create_icns_pillow(output: str):
    iconset = output.replace(".icns", ".iconset")
    os.makedirs(iconset, exist_ok=True)
    make_iconset(iconset)
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", output], check=True)
    shutil.rmtree(iconset)
    print(f"✅ Icono creado: {output}")


def create_icns_fallback(output: str):
    """
    Crea un .icns mínimo sin Pillow usando un PNG 1×1 rojo
    (suficiente para que PyInstaller no falle; reemplaza con tu propio diseño).
    """
    # PNG 1×1 rojo (bytes pre-calculados)
    PNG_1x1_RED = bytes([
        0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A,  # PNG signature
        0x00,0x00,0x00,0x0D,0x49,0x48,0x44,0x52,  # IHDR chunk
        0x00,0x00,0x00,0x01,0x00,0x00,0x00,0x01,
        0x08,0x02,0x00,0x00,0x00,0x90,0x77,0x53,
        0xDE,0x00,0x00,0x00,0x0C,0x49,0x44,0x41,  # IDAT chunk
        0x54,0x08,0xD7,0x63,0xF8,0xCF,0xC0,0x00,
        0x00,0x00,0x02,0x00,0x01,0xE2,0x21,0xBC,
        0x33,0x00,0x00,0x00,0x00,0x49,0x45,0x4E,  # IEND chunk
        0x44,0xAE,0x42,0x60,0x82,
    ])

    # Formato ICNS: cabecera + icono ic08 (256×256 placeholder PNG)
    icon_type = b"ic08"
    payload   = PNG_1x1_RED
    chunk     = icon_type + struct.pack(">I", 8 + len(payload)) + payload
    header    = b"icns" + struct.pack(">I", 8 + len(chunk))

    with open(output, "wb") as f:
        f.write(header + chunk)
    print(f"⚠️  Icono de reserva creado: {output}  (reemplázalo con uno real)")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "icon.icns")

    if HAS_PILLOW:
        create_icns_pillow(out)
    else:
        print("Pillow no instalado — usando icono de reserva.")
        print("Para un icono real: pip install Pillow && python3 create_icon.py")
        create_icns_fallback(out)
