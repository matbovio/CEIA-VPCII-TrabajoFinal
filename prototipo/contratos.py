"""Contratos entre los módulos del pipeline.

Acá se define QUÉ entra y QUÉ sale de cada etapa, sin decir CÓMO se hace.
Cada módulo (detección, OCR, validación) puede cambiar por dentro todo lo que quiera
mientras respete estas firmas. Es lo que en el plan es la tarea SE06.

Convención de imágenes: arrays de numpy en BGR, uint8, forma (alto, ancho, 3).
Es la convención de OpenCV, que es lo que vamos a usar para leer video más adelante.
"""

from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np

# Los cuatro formatos argentinos que acepta el sistema (ver Alcance en el README).
Formato = Literal["auto_viejo", "auto_mercosur", "moto_vieja", "moto_mercosur"]

# Lo que puede pasar con una lectura cuando se la compara con la lista.
Estado = Literal["permitido", "denegado", "no_confiable"]


@dataclass
class Deteccion:
    """Una patente encontrada por el detector en una imagen."""

    caja: tuple[int, int, int, int]  # (x1, y1, x2, y2) en píxeles de la imagen original
    confianza: float  # entre 0 y 1, la que da el detector


@dataclass
class Lectura:
    """Lo que el OCR leyó en el recorte de una patente."""

    texto_crudo: str  # tal cual lo devuelve el motor de OCR, sin tocar
    confianza: float  # entre 0 y 1, la que da el motor de OCR
    texto: Optional[str] = None  # normalizado (ej. "AB123CD"), None si no encaja en ningún formato
    formato: Optional[Formato] = None  # cuál de los cuatro formatos reconoció el postproceso


@dataclass
class Decision:
    """La respuesta final para una patente."""

    estado: Estado
    patente: Optional[str]  # el texto normalizado, o None si la lectura no fue confiable
    confianza: float


# --- Firmas de las tres funciones ---------------------------------------------------
# Cada módulo implementa una. El pipeline solo conoce estas firmas.

def detect(frame: np.ndarray) -> list[Deteccion]:
    """Recibe una imagen BGR y devuelve todas las patentes que encuentra."""
    raise NotImplementedError


def read_plate(recorte: np.ndarray) -> Lectura:
    """Recibe el recorte BGR de UNA patente y devuelve lo que se lee."""
    raise NotImplementedError


def validate(lectura: Lectura) -> Decision:
    """Compara la lectura con la lista de autorizados y decide."""
    raise NotImplementedError
