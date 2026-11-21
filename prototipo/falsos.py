"""Implementaciones falsas de los tres módulos.

Devuelven siempre valores de ejemplo, pero respetan los contratos de contratos.py.
Sirven para probar que el pipeline funciona de punta a punta antes de tener
un detector entrenado o un OCR integrado. Cada paso siguiente reemplaza una de estas.
"""

import numpy as np

from contratos import Decision, Deteccion, Lectura


def detect(frame: np.ndarray) -> list[Deteccion]:
    # Simula una patente en el centro de la imagen, de un 20% de ancho.
    alto, ancho = frame.shape[:2]
    x1, x2 = int(ancho * 0.4), int(ancho * 0.6)
    y1, y2 = int(alto * 0.45), int(alto * 0.55)
    return [Deteccion(caja=(x1, y1, x2, y2), confianza=0.9)]


def read_plate(recorte: np.ndarray) -> Lectura:
    return Lectura(texto_crudo="AB 123 CD", confianza=0.8, texto="AB123CD", formato="auto_mercosur")


def validate(lectura: Lectura) -> Decision:
    if lectura.texto is None:
        return Decision(estado="no_confiable", patente=None, confianza=lectura.confianza)
    autorizadas = {"AB123CD"}
    estado = "permitido" if lectura.texto in autorizadas else "denegado"
    return Decision(estado=estado, patente=lectura.texto, confianza=lectura.confianza)
