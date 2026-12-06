"""Dibuja la salida del pipeline de video sobre el cuadro (tarea PI05).

Por cada vehículo, el recuadro de la patente con el color de su estado y, arriba, la patente más votada con sus
votos. Opcionalmente, un cartel con el mensaje para el conductor ("Acérquese a la cámara", "Acceso permitido"...).
"""

import unicodedata
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from estados import Vehiculo

# Colores en BGR, uno por estado. Son los mismos que usa la app (playa/web/estilos.css).
COLORES = {
    "leyendo": (255, 168, 89),
    "reposicionarse": (28, 159, 255),
    "permitido": (110, 207, 60),
    "denegado": (79, 90, 255),
    "no_confiable": (150, 144, 139),
}

# cv2.putText no tiene acentos ni eñes. Se usa una fuente TrueType del sistema; la primera que exista.
FUENTES = [
    "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf",  # macOS
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
    "C:/Windows/Fonts/arialbd.ttf",  # Windows
]


@lru_cache(maxsize=16)
def _fuente(tamano: int):
    for ruta in FUENTES:
        if Path(ruta).exists():
            return ImageFont.truetype(ruta, tamano), True
    return ImageFont.load_default(size=tamano), False


def _texto_seguro(texto: str, con_acentos: bool) -> str:
    # La fuente de Pillow no tiene acentos: si no hay otra, "Acérquese" se escribe "Acerquese".
    if con_acentos:
        return texto
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def etiqueta(v: Vehiculo, votos_minimos: int) -> str:
    patente = v.patente or "?"
    if v.final:
        return patente
    return f"{patente}  {v.votos}/{votos_minimos}"


def principal(vehiculos: list[Vehiculo]) -> Vehiculo | None:
    """El vehículo del cartel: el de la patente más grande, que es el más cercano a la cámara."""
    return max(vehiculos, key=lambda v: v.caja[2] - v.caja[0], default=None)


def dibujar(frame: np.ndarray, vehiculos: list[Vehiculo], votos_minimos: int = 3, cartel: bool = True) -> np.ndarray:
    salida = frame.copy()
    alto, ancho = salida.shape[:2]
    grosor = max(2, ancho // 320)
    for v in vehiculos:
        x1, y1, x2, y2 = v.caja
        cv2.rectangle(salida, (x1, y1), (x2, y2), COLORES[v.estado], grosor, cv2.LINE_AA)

    # El texto se escribe con Pillow, todo junto, para convertir la imagen una sola vez.
    imagen = Image.fromarray(cv2.cvtColor(salida, cv2.COLOR_BGR2RGB))
    dibujo = ImageDraw.Draw(imagen, "RGBA")
    fuente, con_acentos = _fuente(max(14, ancho // 26))
    for v in vehiculos:
        x1, y1, _, _ = v.caja
        texto = _texto_seguro(etiqueta(v, votos_minimos), con_acentos)
        caja = dibujo.textbbox((0, 0), texto, font=fuente)
        w, h = caja[2] - caja[0], caja[3] - caja[1]
        pad = max(3, h // 4)
        arriba = max(0, y1 - h - 2 * pad - grosor)
        b, g, r = COLORES[v.estado]
        dibujo.rectangle((x1, arriba, x1 + w + 2 * pad, arriba + h + 2 * pad), fill=(r, g, b, 235))
        dibujo.text((x1 + pad - caja[0], arriba + pad - caja[1]), texto, font=fuente, fill=(16, 17, 19))

    v = principal(vehiculos)
    if cartel and v is not None:
        fuente_cartel, con_acentos = _fuente(max(18, ancho // 16))
        mensaje = _texto_seguro(v.mensaje.upper(), con_acentos)
        caja = dibujo.textbbox((0, 0), mensaje, font=fuente_cartel)
        h = caja[3] - caja[1]
        alto_cartel = h * 2
        b, g, r = COLORES[v.estado]
        dibujo.rectangle((0, 0, ancho, alto_cartel), fill=(16, 17, 19, 210))
        dibujo.rectangle((0, alto_cartel - max(3, h // 6), ancho, alto_cartel), fill=(r, g, b, 255))
        dibujo.text(((ancho - (caja[2] - caja[0])) // 2 - caja[0], (alto_cartel - h) // 2 - caja[1]), mensaje,
                    font=fuente_cartel, fill=(r, g, b))
    return cv2.cvtColor(np.asarray(imagen), cv2.COLOR_RGB2BGR)
