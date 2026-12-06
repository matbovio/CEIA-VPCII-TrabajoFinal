"""Los detectores y los OCR que se pueden elegir, cada uno con una clave corta.

Lo usan la app de la playa (playa/) y herramientas/procesar_video.py, así las dos arman los modelos igual.
"""

import csv
from pathlib import Path

from deteccion import DetectorFasterRCNN, DetectorFotoRecortada, DetectorPreentrenado, DetectorYoloPropio
from ocr import OcrEasy, OcrFastPlate

RESULTADOS = Path(__file__).parent / "resultados"

DETECTORES = {
    "yolo26": DetectorYoloPropio,
    "faster_rcnn": DetectorFasterRCNN,
    "yolov9_base": DetectorPreentrenado,
}
NOMBRES_DETECTOR = {
    "yolo26": "YOLO26n propio",
    "faster_rcnn": "Faster R-CNN propio",
    "yolov9_base": "YOLOv9 de terceros (línea base)",
}

OCRS = {"fast_plate": OcrFastPlate, "easyocr": OcrEasy}
NOMBRES_OCR = {"fast_plate": "fast-plate-ocr", "easyocr": "EasyOCR"}
MODELOS_FAST = ["cct-s-v2-global-model", "argentinian-plates-cnn-model", "argentinian-plates-cnn-synth-model"]


def detector_disponible(clave: str) -> bool:
    """Los detectores propios aparecen solo si están sus pesos (los dejan los notebooks 02 y 03)."""
    clase = DETECTORES[clave]
    return clase.disponible() if hasattr(clase, "disponible") else True


def umbral_por_defecto(clave: str) -> float:
    """El umbral elegido con validación: el de mejor F1 (DE04, DE05 y, para la línea base, DE07)."""
    clase = DETECTORES[clave]
    if hasattr(clase, "umbral_por_defecto"):
        return clase.umbral_por_defecto()
    ruta = RESULTADOS / "yolov9_base_umbrales_val.csv"
    if not ruta.exists():
        return 0.40
    with open(ruta, newline="") as f:
        mejor = max(csv.DictReader(f), key=lambda fila: float(fila["f1"]))
    return float(mejor["umbral"])


def crear_detector(clave: str, umbral: float | None = None):
    if clave == "recortada":
        return DetectorFotoRecortada()
    return DETECTORES[clave](umbral=umbral_por_defecto(clave) if umbral is None else umbral)


def crear_ocr(clave: str, modelo_fast: str = MODELOS_FAST[0]):
    return OcrFastPlate(modelo_fast) if clave == "fast_plate" else OcrEasy()
