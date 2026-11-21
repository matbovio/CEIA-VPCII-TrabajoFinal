"""Une las tres etapas: detectar -> recortar -> leer -> validar.

El pipeline no sabe qué detector ni qué OCR se está usando: los recibe como
parámetros. Así se puede cambiar YOLO por Faster R-CNN, o EasyOCR por
fast-plate-ocr, sin tocar este archivo.
"""

from dataclasses import dataclass
from typing import Callable

import numpy as np

from contratos import Decision, Deteccion, Lectura


@dataclass
class Resultado:
    """Todo lo que pasó con una patente, para mostrarlo en la app."""

    deteccion: Deteccion
    recorte: np.ndarray
    lectura: Lectura
    decision: Decision


def recortar(frame: np.ndarray, caja: tuple[int, int, int, int], margen: float = 0.05) -> np.ndarray:
    """Recorta la caja con un margen alrededor, sin salirse de la imagen.

    El margen ayuda al OCR: si la caja del detector queda justa, a veces corta
    el borde de la primera o la última letra.
    """
    alto, ancho = frame.shape[:2]
    x1, y1, x2, y2 = caja
    mx, my = int((x2 - x1) * margen), int((y2 - y1) * margen)
    x1, y1 = max(0, x1 - mx), max(0, y1 - my)
    x2, y2 = min(ancho, x2 + mx), min(alto, y2 + my)
    return frame[y1:y2, x1:x2].copy()


def procesar_imagen(
    frame: np.ndarray,
    detect: Callable[[np.ndarray], list[Deteccion]],
    read_plate: Callable[[np.ndarray], Lectura],
    validate: Callable[[Lectura], Decision],
) -> list[Resultado]:
    resultados = []
    for det in detect(frame):
        recorte = recortar(frame, det.caja)
        lectura = read_plate(recorte)
        decision = validate(lectura)
        resultados.append(Resultado(det, recorte, lectura, decision))
    return resultados


if __name__ == "__main__":
    # Prueba de humo: una imagen negra con las piezas falsas.
    import falsos

    imagen = np.zeros((480, 640, 3), dtype=np.uint8)
    for r in procesar_imagen(imagen, falsos.detect, falsos.read_plate, falsos.validate):
        print("caja:", r.deteccion.caja, "| recorte:", r.recorte.shape)
        print("lectura:", r.lectura)
        print("decisión:", r.decision)
