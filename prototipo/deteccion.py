"""Detectores detrás del contrato detect (tareas DE04, DE05 y DE12).

- DetectorFotoRecortada: supone que la foto ya es la patente. Sirve para probar solo el OCR.
- DetectorPreentrenado: un YOLOv9 ya entrenado con patentes de muchos países (open-image-models).
  No lo entrenamos nosotros; es la línea base.
- DetectorYoloPropio: nuestro YOLO26 ajustado con patentes argentinas (notebooks/02_yolo26.ipynb).
- DetectorFasterRCNN: nuestro Faster R-CNN ajustado con las mismas patentes (notebooks/03_faster_rcnn.ipynb).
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


class DetectorFasterRCNN:
    """Faster R-CNN entrenado por nosotros. Lee los pesos y el umbral que dejó el notebook 03."""

    nombre = "Faster R-CNN propio (patentes argentinas)"

    def __init__(self, config: str = "faster_rcnn_patentes.json", umbral: float | None = None, dispositivo: str = "cpu"):
        import torch
        from torchvision.models.detection import fasterrcnn_resnet50_fpn

        datos = json.loads((MODELOS / config).read_text())
        # Se arma la red vacía (sin bajar los pesos de COCO) y se cargan los nuestros.
        self.modelo = fasterrcnn_resnet50_fpn(weights=None, weights_backbone=None, num_classes=2,
                                              min_size=datos["tamano"], max_size=datos["tamano"])
        self.modelo.load_state_dict(torch.load(MODELOS / datos["pesos"], map_location="cpu"))
        self.modelo.eval().to(dispositivo)
        # Por defecto, el umbral que se eligió con validación (mejor F1). Se puede pisar desde la app.
        self.umbral = datos["umbral"] if umbral is None else umbral
        self.tamano = datos["tamano"]
        self.dispositivo = dispositivo
        self.torch = torch

    @staticmethod
    def disponible(config: str = "faster_rcnn_patentes.json") -> bool:
        return (MODELOS / config).exists()

    @staticmethod
    def umbral_por_defecto(config: str = "faster_rcnn_patentes.json") -> float:
        return json.loads((MODELOS / config).read_text())["umbral"]

    def cajas_y_confianzas(self, frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Todas las cajas del modelo, en píxeles de la imagen original, sin filtrar por el umbral."""
        import cv2

        # La imagen se achica igual que en el entrenamiento (notebook 03): con OpenCV, a lado mayor `tamano`.
        # Si se le deja el achicado a torchvision, el resultado cambia: en validación pierde 0,015 de mAP50-95.
        alto, ancho = frame.shape[:2]
        escala = self.tamano / max(alto, ancho)
        if escala != 1:
            frame = cv2.resize(frame, (round(ancho * escala), round(alto * escala)),
                               interpolation=cv2.INTER_AREA if escala < 1 else cv2.INTER_LINEAR)
        # torchvision espera RGB, entre 0 y 1 y con los canales primero.
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        imagen = self.torch.from_numpy(rgb).permute(2, 0, 1).float().div(255).to(self.dispositivo)
        with self.torch.inference_mode():
            salida = self.modelo([imagen])[0]
        return salida["boxes"].cpu().numpy() / escala, salida["scores"].cpu().numpy()

    def __call__(self, frame: np.ndarray) -> list[Deteccion]:
        cajas, confianzas = self.cajas_y_confianzas(frame)
        elegidas = confianzas >= self.umbral
        return [
            Deteccion(caja=tuple(int(v) for v in caja), confianza=float(conf))
            for caja, conf in zip(cajas[elegidas], confianzas[elegidas])
        ]
