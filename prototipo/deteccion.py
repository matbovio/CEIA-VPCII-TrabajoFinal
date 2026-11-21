"""Detectores detrás del contrato detect (tareas DE04, DE05 y DE12).

- DetectorFotoRecortada: supone que la foto ya es la patente. Sirve para probar solo el OCR.
- DetectorPreentrenado: un YOLOv9 ya entrenado con patentes de muchos países (open-image-models).
  No lo entrenamos nosotros; es la línea base.
- DetectorYoloPropio: nuestro YOLO26 ajustado con patentes argentinas (notebooks/02_yolo26.ipynb).
"""

import json
from pathlib import Path

import numpy as np

from contratos import Deteccion

MODELOS = Path(__file__).parent / "modelos"


class DetectorFotoRecortada:
    nombre = "Foto ya recortada"

    def __call__(self, frame: np.ndarray) -> list[Deteccion]:
        alto, ancho = frame.shape[:2]
        return [Deteccion(caja=(0, 0, ancho, alto), confianza=1.0)]


class DetectorPreentrenado:
    nombre = "YOLOv9 pre-entrenado (open-image-models)"

    def __init__(self, modelo: str = "yolo-v9-t-640-license-plate-end2end", umbral: float = 0.4):
        from open_image_models import create_detector

        # "t" = tiny (el más chico), "640" = tamaño al que se redimensiona la imagen de entrada.
        # Recibe la imagen en BGR, igual que nuestro contrato.
        self.modelo = modelo
        self.detector = create_detector(modelo, conf_thresh=umbral)

    def __call__(self, frame: np.ndarray) -> list[Deteccion]:
        detecciones = []
        for d in self.detector.predict(frame):
            x1, y1, x2, y2 = d.bounding_box.xyxy
            detecciones.append(Deteccion(caja=(int(x1), int(y1), int(x2), int(y2)), confianza=float(d.confidence)))
        return detecciones


class DetectorYoloPropio:
    """YOLO26 entrenado por nosotros. Lee los pesos y el umbral que dejó el notebook 02."""

    nombre = "YOLO26 propio (patentes argentinas)"

    def __init__(self, config: str = "yolo26n_patentes.json", umbral: float | None = None, dispositivo: str = "cpu"):
        from ultralytics import YOLO

        datos = json.loads((MODELOS / config).read_text())
        self.modelo = YOLO(MODELOS / datos["pesos"])
        # Por defecto, el umbral que se eligió con validación (mejor F1). Se puede pisar desde la app.
        self.umbral = datos["umbral"] if umbral is None else umbral
        self.imgsz = datos["imgsz"]
        # En la app se usa la CPU: es lo que va a tener la laptop de la barrera (y el tiempo que se mide).
        self.dispositivo = dispositivo

    @staticmethod
    def disponible(config: str = "yolo26n_patentes.json") -> bool:
        return (MODELOS / config).exists()

    @staticmethod
    def umbral_por_defecto(config: str = "yolo26n_patentes.json") -> float:
        return json.loads((MODELOS / config).read_text())["umbral"]

    def __call__(self, frame: np.ndarray) -> list[Deteccion]:
        # Ultralytics recibe la imagen en BGR, igual que nuestro contrato.
        r = self.modelo.predict(frame, conf=self.umbral, imgsz=self.imgsz, device=self.dispositivo, verbose=False)[0]
        return [
            Deteccion(caja=tuple(int(v) for v in caja), confianza=float(conf))
            for caja, conf in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())
        ]
