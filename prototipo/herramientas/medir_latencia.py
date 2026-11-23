"""Mide cuánto tarda cada detector por imagen, en las mismas condiciones (tarea DE08).

Para que la comparación sea justa:
- Las mismas imágenes (todo el set de validación), cargadas en memoria antes de medir: no se mide el disco.
- Se mide la detección completa: preparar la imagen + correr el modelo + filtrar las cajas con el umbral
  elegido en validación.
- 10 corridas de calentamiento antes de medir (la primera siempre es más lenta) y después 3 pasadas por las
  133 imágenes: cada fila resume 399 tiempos.
- Los modelos propios corren con los MISMOS motores y en los MISMOS chips:
    * PyTorch en CPU (como los corre la app) y en la GPU de la Mac (MPS).
    * ONNX Runtime en CPU y en CoreML, el chip de IA de la Mac (Neural Engine). Lo que CoreML no soporta corre
      en CPU/GPU. Son los únicos motores en los que corre el YOLOv9 base.
- Todo en la misma máquina: la columna `equipo` dice cuál.

Los ONNX de los modelos propios se exportan solos si faltan. Los pesos y los umbrales salen de los .json que
dejan los notebooks 02 y 03.

Uso (desde prototipo/):  caffeinate -is .venv/bin/python herramientas/medir_latencia.py
Deja la tabla en resultados/latencia_detectores.csv.
"""

import os

# Algunas operaciones de torchvision (Faster R-CNN) no están en la GPU de la Mac: con esto corren en CPU.
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

import json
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
MODELOS = AQUI / "modelos"
RESULTADOS = AQUI / "resultados"
CONFIG_YOLO = MODELOS / "yolo26n_patentes.json"
CONFIG_FRCNN = MODELOS / "faster_rcnn_patentes.json"
ONNX_YOLO = MODELOS / "yolo26n_patentes.onnx"
ONNX_FRCNN = MODELOS / "faster_rcnn_patentes.onnx"
CALENTAMIENTO = 10
REPETICIONES = 3

CPU = ["CPUExecutionProvider"]
COREML = ["CoreMLExecutionProvider", "CPUExecutionProvider"]


def umbral_base() -> float:
    """El umbral del YOLOv9 base: el de mejor F1 en validación, que elige evaluar_detectores.py (DE07)."""
    ruta = RESULTADOS / "yolov9_base_umbrales_val.csv"
    if not ruta.exists():
        return 0.40  # el de la app, hasta que se corra DE07
    tabla = pd.read_csv(ruta)
    return float(tabla.loc[tabla["f1"].idxmax(), "umbral"])


def reescalar(bgr, tamano):
    """Achica la imagen a lado mayor `tamano` con OpenCV, igual que DetectorFasterRCNN y que el notebook 03."""
    alto, ancho = bgr.shape[:2]
    escala = tamano / max(alto, ancho)
    if escala != 1:
        bgr = cv2.resize(bgr, (round(ancho * escala), round(alto * escala)),
                         interpolation=cv2.INTER_AREA if escala < 1 else cv2.INTER_LINEAR)
    return bgr, escala


# --- Exportar a ONNX lo que falte -----------------------------------------------------------------------------

def exportar_yolo():
    from ultralytics import YOLO

    datos = json.loads(CONFIG_YOLO.read_text())
    # Exportación por defecto: salida (1, 5, 8400) y las cajas superpuestas se sacan afuera (NMS), en YoloPropioOnnx.
    salida = YOLO(MODELOS / datos["pesos"]).export(format="onnx", imgsz=datos["imgsz"], verbose=False)
    Path(salida).rename(ONNX_YOLO)


def exportar_faster_rcnn():
    import torch
    from deteccion import DetectorFasterRCNN

    detector = DetectorFasterRCNN()
    ejemplo, _ = reescalar(cv2.imread(str(next(iter(sorted(VAL.iterdir()))))), detector.tamano)
    x = torch.from_numpy(cv2.cvtColor(ejemplo, cv2.COLOR_BGR2RGB)).permute(2, 0, 1).float().div(255)
    # El exportador clásico (dynamo=False) es el que soporta Faster R-CNN de torchvision. Alto y ancho quedan
    # libres porque cada foto tiene su proporción.
    torch.onnx.export(detector.modelo, ([x],), str(ONNX_FRCNN), opset_version=17, dynamo=False,
                      input_names=["imagen"], output_names=["cajas", "clases", "confianzas"],
                      dynamic_axes={"imagen": {1: "alto", 2: "ancho"}})


# --- Detectores ----------------------------------------------------------------------------------------------
# Cada uno recibe una imagen BGR y devuelve [(x1, y1, x2, y2, confianza)] en píxeles de la imagen original.

class YoloPropioOnnx:
    """Nuestro YOLO26 exportado a ONNX, corrido a mano con ONNX Runtime.

    Hace lo mismo que Ultralytics: lleva la imagen a 640x640 sin deformarla (rellenando con gris),
    corre el modelo y se queda con las cajas por encima del umbral, sacando las superpuestas (NMS).
    """

    def __init__(self, providers, iou_nms=0.7):
        datos = json.loads(CONFIG_YOLO.read_text())
        self.sesion = ort.InferenceSession(str(ONNX_YOLO), providers=providers)
        self.entrada = self.sesion.get_inputs()[0].name
        self.umbral, self.tam, self.iou_nms = datos["umbral"], datos["imgsz"], iou_nms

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

    def __init__(self, dispositivo):
        from ultralytics import YOLO

        datos = json.loads(CONFIG_YOLO.read_text())
        self.modelo, self.dispositivo = YOLO(MODELOS / datos["pesos"]), dispositivo
        self.umbral, self.imgsz = datos["umbral"], datos["imgsz"]

    def __call__(self, bgr):
        r = self.modelo.predict(bgr, conf=self.umbral, imgsz=self.imgsz, device=self.dispositivo, verbose=False)[0]
        return [(*c, float(p)) for c, p in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())]


class FasterRcnnOnnx:
    """Nuestro Faster R-CNN exportado a ONNX. Prepara la imagen igual que DetectorFasterRCNN."""

    def __init__(self, providers):
        datos = json.loads(CONFIG_FRCNN.read_text())
        self.sesion = ort.InferenceSession(str(ONNX_FRCNN), providers=providers)
        self.entrada = self.sesion.get_inputs()[0].name
        self.umbral, self.tamano = datos["umbral"], datos["tamano"]

    def __call__(self, bgr):
        chica, escala = reescalar(bgr, self.tamano)
        x = cv2.cvtColor(chica, cv2.COLOR_BGR2RGB).transpose(2, 0, 1).astype(np.float32) / 255.0
        cajas, _, conf = self.sesion.run(None, {self.entrada: x})
        elegidas = conf >= self.umbral
        return [(*(c / escala), float(p)) for c, p in zip(cajas[elegidas], conf[elegidas])]


class FasterRcnnTorch:
    """Nuestro Faster R-CNN con PyTorch: la misma clase que usa la app."""

    def __init__(self, dispositivo):
        from deteccion import DetectorFasterRCNN

        self.detector = DetectorFasterRCNN(dispositivo=dispositivo)

    def __call__(self, bgr):
        cajas, conf = self.detector.cajas_y_confianzas(bgr)
        elegidas = conf >= self.detector.umbral
        return [(*c, float(p)) for c, p in zip(cajas[elegidas], conf[elegidas])]


class YoloV9Base:
    """El YOLOv9 pre-entrenado de open-image-models (la línea base)."""

    def __init__(self, providers):
        from open_image_models import create_detector
        self.detector = create_detector("yolo-v9-t-640-license-plate-end2end", conf_thresh=umbral_base(),
                                        providers=providers)

    def __call__(self, bgr):
        return [(*d.bounding_box.xyxy, float(d.confidence)) for d in self.detector.predict(bgr)]


def medir(detector, imagenes):
    for img in imagenes[:CALENTAMIENTO]:
        detector(img)
    tiempos, salidas = [], []
    for repeticion in range(REPETICIONES):
        for img in imagenes:
            t0 = time.perf_counter()
            salida = detector(img)
            tiempos.append((time.perf_counter() - t0) * 1000)
            if repeticion == 0:
                salidas.append(salida)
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
    for config in (CONFIG_YOLO, CONFIG_FRCNN):
        if not config.exists():
            sys.exit(f"Falta {config.name}: corré antes el notebook que entrena ese modelo.")
    if not ONNX_YOLO.exists():
        exportar_yolo()
    if not ONNX_FRCNN.exists():
        exportar_faster_rcnn()

    imagenes = [cv2.imread(str(p)) for p in sorted(VAL.iterdir())]
    if platform.system() == "Darwin":
        chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    else:
        chip = platform.processor()
    pesos_yolo = json.loads(CONFIG_YOLO.read_text())["pesos"]
    pesos_frcnn = json.loads(CONFIG_FRCNN.read_text())["pesos"]
    print(f"{len(imagenes)} imágenes de validación x {REPETICIONES} | {chip} | {platform.platform()}")

    yolo, frcnn, base = "YOLO26n propio", "Faster R-CNN propio", "YOLOv9 base (terceros)"
    configuraciones = [
        (base, "ONNX Runtime", "CPU", "yolo-v9-t-640-license-plate-end2end", lambda: YoloV9Base(CPU)),
        (base, "ONNX Runtime", "chip de IA (CoreML)", "yolo-v9-t-640-license-plate-end2end", lambda: YoloV9Base(COREML)),
        (yolo, "ONNX Runtime", "CPU", pesos_yolo, lambda: YoloPropioOnnx(CPU)),
        (yolo, "ONNX Runtime", "chip de IA (CoreML)", pesos_yolo, lambda: YoloPropioOnnx(COREML)),
        (yolo, "PyTorch", "CPU", pesos_yolo, lambda: YoloPropioTorch("cpu")),
        (yolo, "PyTorch", "GPU de la Mac (MPS)", pesos_yolo, lambda: YoloPropioTorch("mps")),
        (frcnn, "ONNX Runtime", "CPU", pesos_frcnn, lambda: FasterRcnnOnnx(CPU)),
        (frcnn, "ONNX Runtime", "chip de IA (CoreML)", pesos_frcnn, lambda: FasterRcnnOnnx(COREML)),
        (frcnn, "PyTorch", "CPU", pesos_frcnn, lambda: FasterRcnnTorch("cpu")),
        (frcnn, "PyTorch", "GPU de la Mac (MPS)", pesos_frcnn, lambda: FasterRcnnTorch("mps")),
    ]

    filas, salidas_por_config = [], {}
    for modelo, motor, chip_usado, pesos, crear in configuraciones:
        try:
            tiempos, salidas = medir(crear(), imagenes)
        except Exception as error:
            # Una combinación que no corre queda en la tabla, con el motivo, en lugar de cortar la medición.
            # Ejemplo: CoreML no acepta tensores vacíos, y Faster R-CNN los produce cuando un nivel de la
            # pirámide de características se queda sin propuestas.
            motivo = str(error).split("Status Message:")[-1].strip()[:200]
            filas.append(dict(modelo=modelo, motor=motor, hardware=chip_usado, pesos=pesos, nota=f"no corre: {motivo}"))
            print(f"  {modelo:24s} {motor:13s} {chip_usado:22s}  NO CORRE: {motivo}")
            continue
        salidas_por_config[(modelo, motor, chip_usado)] = salidas
        filas.append(dict(modelo=modelo, motor=motor, hardware=chip_usado,
                          ms_media=round(tiempos.mean(), 1), ms_mediana=round(float(np.median(tiempos)), 1),
                          ms_p95=round(float(np.percentile(tiempos, 95)), 1),
                          fps=round(1000 / tiempos.mean(), 1), cajas=sum(len(s) for s in salidas), pesos=pesos))
        print(f"  {modelo:24s} {motor:13s} {chip_usado:22s} {tiempos.mean():7.1f} ms  ({1000 / tiempos.mean():.0f} FPS)")

    # Control: exportar a ONNX o cambiar de chip no tiene que cambiar las detecciones.
    for propio in (yolo, frcnn):
        ref = salidas_por_config[(propio, "PyTorch", "CPU")]
        for fila in filas:
            clave = (fila["modelo"], fila["motor"], fila["hardware"])
            if fila["modelo"] == propio and clave in salidas_por_config:
                fila["coincide_con_pytorch_cpu"] = round(coincidencia(ref, salidas_por_config[clave]), 3)

    tabla = pd.DataFrame(filas)
    tabla["equipo"] = chip
    RESULTADOS.mkdir(exist_ok=True)
    tabla.to_csv(RESULTADOS / "latencia_detectores.csv", index=False)
    print()
    print(tabla.drop(columns="equipo").to_string(index=False))
