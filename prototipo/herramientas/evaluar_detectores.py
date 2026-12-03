"""Evalúa los detectores sobre un conjunto de fotos y deja una fila por modelo en un CSV (tarea DE07).

Es el único lugar del repo que abre el test (ver docs/protocolo-evaluacion.md). Todos los modelos se miden con
el mismo código:
- mAP50 y mAP50-95 con las funciones de Ultralytics, con todas las cajas de confianza >= 0,001, como YOLO.val.
- Precisión, recall y F1 con el umbral de cada modelo, elegido en validación. La línea base no se entrena, así
  que su umbral se elige acá con el mismo barrido sobre validación.

Uso (desde prototipo/):
    .venv/bin/python herramientas/evaluar_detectores.py --split val     # control: tiene que dar lo de los notebooks
    .venv/bin/python herramientas/evaluar_detectores.py --split test    # los números del paper
    .venv/bin/python herramientas/evaluar_detectores.py --split test --modelos yolo26n_sin_aumento
    .venv/bin/python herramientas/evaluar_detectores.py --split test --datos <carpeta> --conjunto propio

--datos apunta a cualquier dataset en formato YOLO (images/<split>/ y labels/<split>/). El resultado va a
resultados/evaluacion_<conjunto>_<split>.csv. Si el CSV ya existe, se reemplazan solo las filas de los
modelos evaluados.
"""

import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import torch
from ultralytics.utils.metrics import ap_per_class, box_iou

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))

MODELOS = AQUI / "modelos"
RESULTADOS = AQUI / "resultados"
DATOS = AQUI / "datos_entrenamiento" / "dataset_patentes"
CONF_MINIMA = 0.001  # para el mAP, como YOLO.val
IOUS = torch.linspace(0.5, 0.95, 10)
UMBRALES = np.round(np.arange(0.05, 0.96, 0.05), 2)  # la misma grilla que los notebooks 02 y 03


# --- Modelos ------------------------------------------------------------------------------------------------
# Cada uno recibe una imagen BGR y devuelve (cajas xyxy en píxeles de la imagen original, confianzas).

class Yolo26:
    def __init__(self, config: str, dispositivo: str):
        from ultralytics import YOLO

        datos = json.loads((MODELOS / config).read_text())
        self.modelo, self.imgsz, self.dispositivo = YOLO(MODELOS / datos["pesos"]), datos["imgsz"], dispositivo
        self.umbral, self.pesos = datos["umbral"], datos["pesos"]

    def __call__(self, bgr):
        r = self.modelo.predict(bgr, conf=CONF_MINIMA, iou=0.7, max_det=300, imgsz=self.imgsz,
                                device=self.dispositivo, verbose=False)[0]
        return r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()


class FasterRCNN:
    def __init__(self, config: str, dispositivo: str):
        from deteccion import DetectorFasterRCNN

        # La misma clase que usa la app, con el mismo achicado de la imagen que en el entrenamiento. Para el mAP
        # hacen falta también las cajas poco confiables, como en el notebook 03: se bajan los filtros de torchvision.
        self.detector = DetectorFasterRCNN(config, dispositivo=dispositivo)
        self.detector.modelo.roi_heads.score_thresh = CONF_MINIMA
        self.detector.modelo.roi_heads.detections_per_img = 300
        self.umbral = self.detector.umbral
        self.pesos = json.loads((MODELOS / config).read_text())["pesos"]

    def __call__(self, bgr):
        return self.detector.cajas_y_confianzas(bgr)


class Yolov9Base:
    """La línea base: YOLOv9 ya entrenado por terceros (open-image-models). Devuelve cajas en píxeles enteros."""

    umbral = None  # no se entrenó con nuestros datos: se elige en validación (ver umbral_de_validacion)
    pesos = "yolo-v9-t-640-license-plate-end2end"

    def __init__(self, dispositivo: str):
        from open_image_models import create_detector

        self.detector = create_detector(self.pesos, conf_thresh=CONF_MINIMA, providers=["CPUExecutionProvider"])

    def __call__(self, bgr):
        detecciones = self.detector.predict(bgr)
        if not detecciones:
            return np.zeros((0, 4)), np.zeros(0)
        return (np.array([d.bounding_box.xyxy for d in detecciones], dtype=float),
                np.array([d.confidence for d in detecciones], dtype=float))


CATALOGO = {
    "yolov9_base": (lambda d: Yolov9Base(d), None),
    "yolo26n": (lambda d: Yolo26("yolo26n_patentes.json", d), "yolo26n_patentes.json"),
    "yolo26n_sin_aumento": (lambda d: Yolo26("yolo26n_sin_aumento_patentes.json", d), "yolo26n_sin_aumento_patentes.json"),
    "faster_rcnn": (lambda d: FasterRCNN("faster_rcnn_patentes.json", d), "faster_rcnn_patentes.json"),
}


# --- Datos y métricas ---------------------------------------------------------------------------------------

def cargar(datos: Path, split: str) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """(nombre, imagen BGR, cajas reales xyxy en píxeles) de cada foto del split."""
    muestras = []
    for ruta in sorted((datos / "images" / split).iterdir()):
        imagen = cv2.imread(str(ruta))
        alto, ancho = imagen.shape[:2]
        cajas = []
        etiqueta = datos / "labels" / split / (ruta.stem + ".txt")
        if etiqueta.exists():
            for linea in etiqueta.read_text().splitlines():
                if linea.strip():
                    _, x, y, w, h = map(float, linea.split())
                    cajas.append(((x - w / 2) * ancho, (y - h / 2) * alto, (x + w / 2) * ancho, (y + h / 2) * alto))
        muestras.append((ruta.name, imagen, np.array(cajas, dtype=np.float32).reshape(-1, 4)))
    return muestras


def aciertos(reales: torch.Tensor, predichas: torch.Tensor) -> np.ndarray:
    """Para cada caja predicha y cada umbral de IoU, si es un acierto. Mismo criterio que Ultralytics."""
    correctas = np.zeros((len(predichas), len(IOUS)), dtype=bool)
    if len(reales) == 0 or len(predichas) == 0:
        return correctas
    iou = box_iou(reales, predichas).numpy()
    for k, umbral in enumerate(IOUS.tolist()):
        pares = np.array(np.nonzero(iou >= umbral)).T
        if len(pares) > 1:
            pares = pares[iou[pares[:, 0], pares[:, 1]].argsort()[::-1]]
            pares = pares[np.unique(pares[:, 1], return_index=True)[1]]
            pares = pares[np.unique(pares[:, 0], return_index=True)[1]]
        if len(pares):
            correctas[pares[:, 1], k] = True
    return correctas


def medir_map(predicciones) -> dict:
    """predicciones: una tupla (cajas reales, cajas predichas, confianzas) por imagen."""
    todas_ok, todas_conf, n_reales = [], [], 0
    for reales, predichas, confianzas in predicciones:
        reales = torch.as_tensor(reales, dtype=torch.float32).reshape(-1, 4)
        predichas = torch.as_tensor(np.asarray(predichas), dtype=torch.float32).reshape(-1, 4)
        todas_ok.append(aciertos(reales, predichas))
        todas_conf.append(np.asarray(confianzas, dtype=np.float32).reshape(-1))
        n_reales += len(reales)
    ok, conf = np.concatenate(todas_ok), np.concatenate(todas_conf)
    if len(conf) == 0:
        return dict(precision=0.0, recall=0.0, mAP50=0.0, mAP50_95=0.0)
    salida = ap_per_class(ok, conf, np.zeros(len(conf)), np.zeros(n_reales))
    p, r, ap = salida[2], salida[3], salida[5]
    return dict(precision=float(p[0]), recall=float(r[0]), mAP50=float(ap[0, 0]), mAP50_95=float(ap[0].mean()))


def iou(a, b) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def contar(predicciones, umbral: float) -> dict:
    """Aciertos, falsos positivos y patentes sin detectar con un umbral (IoU >= 0,5), como los notebooks."""
    vp = fp = fn = 0
    for reales, cajas, confianzas in predicciones:
        elegidas = [c for conf, c in sorted(zip(confianzas, cajas), key=lambda t: -t[0]) if conf >= umbral]
        usadas = set()
        for c in elegidas:
            mejor_iou, k = max([(iou(c, r), k) for k, r in enumerate(reales) if k not in usadas], default=(0, None))
            if mejor_iou >= 0.5:
                vp += 1
                usadas.add(k)
            else:
                fp += 1
        fn += len(reales) - len(usadas)
    p = vp / (vp + fp) if vp + fp else 0.0
    r = vp / (vp + fn) if vp + fn else 0.0
    return dict(umbral=float(umbral), vp=vp, fp=fp, fn=fn, precision=round(p, 4), recall=round(r, 4),
                f1=round(2 * p * r / (p + r), 4) if p + r else 0.0)


def predecir(modelo, muestras) -> list:
    return [(reales, *modelo(imagen)) for _, imagen, reales in muestras]


def umbral_de_validacion(nombre: str, modelo, dispositivo: str) -> float:
    """Para la línea base: el umbral con mejor F1 en validación, con la misma grilla que los notebooks."""
    predicciones = predecir(modelo, cargar(DATOS, "val"))
    tabla = pd.DataFrame([contar(predicciones, u) for u in UMBRALES])
    tabla.to_csv(RESULTADOS / f"{nombre}_umbrales_val.csv", index=False)
    return float(tabla.loc[tabla["f1"].idxmax(), "umbral"])


# --- Programa -----------------------------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", default="val", help="val o test")
    parser.add_argument("--datos", type=Path, default=DATOS, help="dataset en formato YOLO")
    parser.add_argument("--conjunto", default="publico", help="nombre del dataset, para el CSV")
    parser.add_argument("--modelos", nargs="*", default=None, help=f"de {list(CATALOGO)}; por defecto, todos los que tengan pesos")
    parser.add_argument("--dispositivo", default="cpu", help="cpu (por defecto, como la app), mps o cuda")
    args = parser.parse_args()

    nombres = args.modelos or [n for n, (_, config) in CATALOGO.items() if config is None or (MODELOS / config).exists()]
    muestras = cargar(args.datos.resolve(), args.split)
    n_patentes = sum(len(r) for _, _, r in muestras)
    equipo = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip() \
        if platform.system() == "Darwin" else platform.processor()
    print(f"{args.conjunto}/{args.split}: {len(muestras)} imágenes, {n_patentes} patentes | {equipo} | {args.dispositivo}")

    # Control: con predicciones iguales a las cajas reales tiene que dar 0,995 (Ultralytics integra en 101 puntos).
    control = medir_map([(r, r, np.ones(len(r))) for _, _, r in muestras])
    assert min(control.values()) >= 0.99, f"la medición no da 0,995 con predicciones perfectas: {control}"

    filas = []
    for nombre in nombres:
        modelo = CATALOGO[nombre][0](args.dispositivo)
        umbral = modelo.umbral
        if umbral is None:
            umbral = umbral_de_validacion(nombre, modelo, args.dispositivo)
        predicciones = predecir(modelo, muestras)
        m, c = medir_map(predicciones), contar(predicciones, umbral)
        filas.append({
            "modelo": nombre, "conjunto": args.conjunto, "split": args.split,
            "imagenes": len(muestras), "patentes": n_patentes,
            "precision": round(m["precision"], 4), "recall": round(m["recall"], 4),
            "mAP50": round(m["mAP50"], 4), "mAP50-95": round(m["mAP50_95"], 4),
            "umbral": umbral, "vp": c["vp"], "fp": c["fp"], "fn": c["fn"],
            "precision_umbral": c["precision"], "recall_umbral": c["recall"], "f1_umbral": c["f1"],
            "pesos": modelo.pesos, "dispositivo": args.dispositivo, "equipo": equipo,
        })
        print(f"  {nombre:20s} mAP50 {m['mAP50']:.4f}  mAP50-95 {m['mAP50_95']:.4f}  "
              f"| umbral {umbral:.2f}: P {c['precision']:.3f} R {c['recall']:.3f} F1 {c['f1']:.3f}")

    RESULTADOS.mkdir(exist_ok=True)
    destino = RESULTADOS / f"evaluacion_{args.conjunto}_{args.split}.csv"
    tabla = pd.DataFrame(filas)
    if destino.exists():  # se reemplazan solo las filas de los modelos que se acaban de evaluar
        anterior = pd.read_csv(destino)
        tabla = pd.concat([anterior[~anterior["modelo"].isin(nombres)], tabla], ignore_index=True)
    orden = {n: i for i, n in enumerate(CATALOGO)}
    tabla = tabla.sort_values("modelo", key=lambda s: s.map(orden)).reset_index(drop=True)
    tabla.to_csv(destino, index=False)
    print("Guardado:", destino)

    # En validación, cada modelo propio tiene que dar lo mismo que el notebook que lo entrenó.
    if args.split == "val" and args.conjunto == "publico":
        for nombre in nombres:
            ruta = RESULTADOS / f"{nombre}_val.csv"
            if ruta.exists():
                nb = pd.read_csv(ruta).iloc[0]
                fila = tabla[tabla["modelo"] == nombre].iloc[0]
                print(f"  control {nombre:20s} mAP50 {fila['mAP50'] - nb['mAP50']:+.4f}  "
                      f"mAP50-95 {fila['mAP50-95'] - nb['mAP50-95']:+.4f}  (este script menos el notebook)")


if __name__ == "__main__":
    main()
