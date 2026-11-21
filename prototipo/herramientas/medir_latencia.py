"""Mide cuánto tarda cada detector por imagen, en las mismas condiciones (borrador de DE08).

Para que la comparación sea justa:
- Las mismas imágenes (todo el set de validación), cargadas en memoria antes de medir: no se mide el disco.
- Se mide la detección completa: preparar la imagen + correr el modelo + filtrar las cajas.
- 10 corridas de calentamiento antes de medir (la primera siempre es más lenta).
- Los dos modelos corren con el MISMO motor (ONNX Runtime) y en el MISMO chip:
    * CPU: el procesador, lo que tendría cualquier laptop.
    * CoreML: el chip de IA de la Mac (Neural Engine), con lo que CoreML no soporte en CPU/GPU.
  Además se mide nuestro YOLO26 con PyTorch (CPU y GPU de la Mac), que es como lo corre la app.

Uso (desde prototipo/):  .venv/bin/python herramientas/medir_latencia.py
Deja la tabla en resultados/latencia_detectores.csv.
"""

import platform
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
import pandas as pd

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))

VAL = AQUI / "datos_entrenamiento" / "dataset_patentes" / "images" / "val"
ONNX_PROPIO = AQUI / "modelos" / "yolo26n_patentes.onnx"
PT_PROPIO = AQUI / "modelos" / "yolo26n_patentes.pt"
UMBRAL_PROPIO = 0.55  # el elegido con validación
UMBRAL_BASE = 0.40    # el que usa la app para el YOLOv9 prestado
CALENTAMIENTO = 10

CPU = ["CPUExecutionProvider"]
COREML = ["CoreMLExecutionProvider", "CPUExecutionProvider"]


class YoloPropioOnnx:
    """Nuestro YOLO26 exportado a ONNX, corrido a mano con ONNX Runtime.

    Hace lo mismo que Ultralytics: lleva la imagen a 640x640 sin deformarla (rellenando con gris),
    corre el modelo y se queda con las cajas por encima del umbral, sacando las superpuestas (NMS).
    """

    def __init__(self, providers, umbral=UMBRAL_PROPIO, tam=640, iou_nms=0.7):
        self.sesion = ort.InferenceSession(str(ONNX_PROPIO), providers=providers)
        self.entrada = self.sesion.get_inputs()[0].name
        self.umbral, self.tam, self.iou_nms = umbral, tam, iou_nms

    def __call__(self, bgr):
        alto, ancho = bgr.shape[:2]
        escala = min(self.tam / alto, self.tam / ancho)
        nuevo_ancho, nuevo_alto = round(ancho * escala), round(alto * escala)
        dx, dy = (self.tam - nuevo_ancho) // 2, (self.tam - nuevo_alto) // 2
        lienzo = np.full((self.tam, self.tam, 3), 114, np.uint8)
        lienzo[dy:dy + nuevo_alto, dx:dx + nuevo_ancho] = cv2.resize(bgr, (nuevo_ancho, nuevo_alto),
                                                                     interpolation=cv2.INTER_LINEAR)
        x = lienzo[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0  # BGR->RGB, HWC->NCHW

        salida = self.sesion.run(None, {self.entrada: x})[0][0]  # (5, 8400): cx, cy, w, h, confianza
        conf = salida[4]
        elegidas = conf >= self.umbral
        if not elegidas.any():
            return []
        cx, cy, w, h = salida[:4, elegidas]
        cajas = np.stack([cx - w / 2, cy - h / 2, w, h], axis=1)
        indices = cv2.dnn.NMSBoxes(cajas.tolist(), conf[elegidas].tolist(), self.umbral, self.iou_nms)
        resultado = []
        for i in np.array(indices).flatten():
            x1, y1, cw, ch = cajas[i]
            resultado.append(((x1 - dx) / escala, (y1 - dy) / escala,
                              (x1 + cw - dx) / escala, (y1 + ch - dy) / escala, float(conf[elegidas][i])))
        return resultado


class YoloPropioTorch:
    """Nuestro YOLO26 con PyTorch, como lo corre la app."""

    def __init__(self, dispositivo, umbral=UMBRAL_PROPIO):
        from ultralytics import YOLO
        self.modelo, self.dispositivo, self.umbral = YOLO(PT_PROPIO), dispositivo, umbral

    def __call__(self, bgr):
        r = self.modelo.predict(bgr, conf=self.umbral, imgsz=640, device=self.dispositivo, verbose=False)[0]
        return [(*c, float(p)) for c, p in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())]


class YoloV9Base:
    """El YOLOv9 pre-entrenado de open-image-models (la línea base)."""

    def __init__(self, providers, umbral=UMBRAL_BASE):
        from open_image_models import create_detector
        self.detector = create_detector("yolo-v9-t-640-license-plate-end2end", conf_thresh=umbral,
                                        providers=providers)

    def __call__(self, bgr):
        return [(*d.bounding_box.xyxy, float(d.confidence)) for d in self.detector.predict(bgr)]


def medir(detector, imagenes):
    for img in imagenes[:CALENTAMIENTO]:
        detector(img)
    tiempos, salidas = [], []
    for img in imagenes:
        t0 = time.perf_counter()
        salidas.append(detector(img))
        tiempos.append((time.perf_counter() - t0) * 1000)
    return np.array(tiempos), salidas


def iou(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0


def coincidencia(referencia, otra):
    """Qué fracción de las cajas de referencia tiene una gemela (IoU >= 0,9) en la otra corrida."""
    total = acertadas = 0
    for ref, cand in zip(referencia, otra):
        for r in ref:
            total += 1
            acertadas += any(iou(r, c) >= 0.9 for c in cand)
    return acertadas / total if total else float("nan")


if __name__ == "__main__":
    imagenes = [cv2.imread(str(p)) for p in sorted(VAL.iterdir())]
    chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    print(f"{len(imagenes)} imágenes de validación | {chip} | {platform.platform()}")

    configuraciones = [
        ("YOLOv9 base (terceros)", "ONNX Runtime", "CPU", lambda: YoloV9Base(CPU)),
        ("YOLOv9 base (terceros)", "ONNX Runtime", "chip de IA (CoreML)", lambda: YoloV9Base(COREML)),
        ("YOLO26n propio", "ONNX Runtime", "CPU", lambda: YoloPropioOnnx(CPU)),
        ("YOLO26n propio", "ONNX Runtime", "chip de IA (CoreML)", lambda: YoloPropioOnnx(COREML)),
        ("YOLO26n propio", "PyTorch", "CPU", lambda: YoloPropioTorch("cpu")),
        ("YOLO26n propio", "PyTorch", "GPU de la Mac (MPS)", lambda: YoloPropioTorch("mps")),
    ]

    filas, salidas_por_config = [], {}
    for modelo, motor, chip_usado, crear in configuraciones:
        tiempos, salidas = medir(crear(), imagenes)
        salidas_por_config[(modelo, motor, chip_usado)] = salidas
        filas.append(dict(modelo=modelo, motor=motor, hardware=chip_usado,
                          ms_media=round(tiempos.mean(), 1), ms_mediana=round(float(np.median(tiempos)), 1),
                          ms_p95=round(float(np.percentile(tiempos, 95)), 1),
                          fps=round(1000 / tiempos.mean(), 1), cajas=sum(len(s) for s in salidas)))
        print(f"  {modelo:24s} {motor:13s} {chip_usado:22s} {tiempos.mean():6.1f} ms  ({1000 / tiempos.mean():.0f} FPS)")

    # Control: exportar a ONNX o cambiar de chip no tiene que cambiar las detecciones.
    ref = salidas_por_config[("YOLO26n propio", "PyTorch", "CPU")]
    for fila in filas:
        if fila["modelo"] == "YOLO26n propio":
            fila["coincide_con_pytorch_cpu"] = round(coincidencia(ref, salidas_por_config[
                (fila["modelo"], fila["motor"], fila["hardware"])]), 3)

    tabla = pd.DataFrame(filas)
    tabla["equipo"] = chip
    (AQUI / "resultados").mkdir(exist_ok=True)
    tabla.to_csv(AQUI / "resultados" / "latencia_detectores.csv", index=False)
    print()
    print(tabla.drop(columns="equipo").to_string(index=False))
