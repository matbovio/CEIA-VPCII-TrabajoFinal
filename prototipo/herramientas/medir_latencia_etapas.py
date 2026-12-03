"""Mide cuánto tarda cada etapa del sistema sobre una imagen (tarea PI12).

Recorre las mismas etapas que `procesar_imagen()` del pipeline, pero con un cronómetro en cada una:
  1. detección (YOLO26n, PyTorch en CPU, como la app),
  2. recorte de cada caja (`recortar`),
  3. OCR (el modelo de fast-plate-ocr, sin la corrección),
  4. corrección por formato (`normalizar`),
  5. validación contra la lista de autorizados (`Validador`).

Total por patente = detección de su imagen + recorte + OCR + corrección + validación de esa patente.
Total por imagen = todo lo que tarda una imagen, con todas sus patentes. FPS = 1000 / ms por imagen.

Igual que DE08: las 133 fotos de validación, cargadas en memoria, 10 de calentamiento y 3 pasadas.
El registro de la validación se escribe en una carpeta temporal, así no se toca el de la app.

Uso (desde prototipo/):  .venv/bin/python herramientas/medir_latencia_etapas.py
Deja resultados/latencia_etapas.csv.
"""

import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))

from deteccion import DetectorYoloPropio  # noqa: E402
from ocr import OcrFastPlate  # noqa: E402
from contratos import Lectura  # noqa: E402
from pipeline import recortar  # noqa: E402
from postproceso import normalizar  # noqa: E402
from validacion import Validador  # noqa: E402

VAL = AQUI / "datos_entrenamiento" / "dataset_patentes" / "images" / "val"
AUTORIZADAS = AQUI / "datos" / "autorizadas.csv"
SALIDA = AQUI / "resultados" / "latencia_etapas.csv"
CALENTAMIENTO = 10
PASADAS = 3


def equipo() -> str:
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return platform.processor()


def ms_desde(inicio: float) -> float:
    return (time.perf_counter() - inicio) * 1000


def procesar(imagen, detectar, ocr, validar, tiempos: dict | None) -> None:
    """Una imagen por todas las etapas. Si `tiempos` es None, no anota (calentamiento)."""
    t_img = time.perf_counter()
    t = time.perf_counter()
    detecciones = detectar(imagen)
    ms_det = ms_desde(t)
    ms_cronometrado = ms_det
    for det in detecciones:
        t = time.perf_counter()
        recorte = recortar(imagen, det.caja)
        ms_rec = ms_desde(t)

        t = time.perf_counter()
        texto_crudo, confianza = ocr(recorte)
        ms_ocr = ms_desde(t)

        t = time.perf_counter()
        texto, formato = normalizar(texto_crudo)
        ms_cor = ms_desde(t)

        t = time.perf_counter()
        validar(Lectura(texto_crudo=texto_crudo, confianza=confianza, texto=texto, formato=formato))
        ms_val = ms_desde(t)

        ms_cronometrado += ms_rec + ms_ocr + ms_cor + ms_val
        if tiempos is not None:
            for etapa, ms in (("Recorte", ms_rec), ("OCR", ms_ocr), ("Corrección por formato", ms_cor), ("Validación", ms_val)):
                tiempos[etapa].append(ms)
            tiempos["Total por patente"].append(ms_det + ms_rec + ms_ocr + ms_cor + ms_val)
    if tiempos is not None:
        tiempos["Detección"].append(ms_det)
        tiempos["Total por imagen"].append(ms_desde(t_img))
        tiempos["_cronometrado"].append(ms_cronometrado)


def main() -> None:
    imagenes = [cv2.imread(str(p)) for p in sorted(VAL.iterdir())]
    chip = equipo()
    print(f"{len(imagenes)} imágenes de validación | {chip} | {platform.platform()}")

    detectar = DetectorYoloPropio(dispositivo="cpu")
    motor = OcrFastPlate()

    def ocr(recorte):
        # El modelo solo, sin la corrección por formato (que se mide aparte).
        imagen = cv2.cvtColor(recorte, cv2.COLOR_BGR2GRAY if motor.color == "grayscale" else cv2.COLOR_BGR2RGB)
        pred = motor.recognizer.run_one(imagen, return_confidence=True)
        confianza = float(np.min(pred.char_probs)) if pred.char_probs is not None else 0.0
        return pred.plate, confianza

    with tempfile.TemporaryDirectory() as carpeta:
        validar = Validador(AUTORIZADAS, Path(carpeta) / "registro.csv")
        for imagen in imagenes[:CALENTAMIENTO]:
            procesar(imagen, detectar, ocr, validar, None)
        etapas = ["Detección", "Recorte", "OCR", "Corrección por formato", "Validación", "Total por patente", "Total por imagen"]
        tiempos = {e: [] for e in etapas + ["_cronometrado"]}
        for _ in range(PASADAS):
            for imagen in imagenes:
                procesar(imagen, detectar, ocr, validar, tiempos)

    filas = []
    for etapa in etapas:
        v = np.array(tiempos[etapa])
        filas.append(dict(etapa=etapa, mediciones=len(v), ms_media=round(v.mean(), 3), ms_mediana=round(float(np.median(v)), 3),
                          ms_p95=round(float(np.percentile(v, 95)), 3)))
    tabla = pd.DataFrame(filas)
    ms_img = tabla.loc[tabla.etapa == "Total por imagen", "ms_media"].item()
    tabla["fps"] = None
    tabla.loc[tabla.etapa == "Total por imagen", "fps"] = round(1000 / ms_img, 1)
    tabla["detector"] = "YOLO26n, PyTorch CPU"
    tabla["ocr"] = f"fast-plate-ocr {motor.modelo}, CPU"
    tabla["equipo"] = chip

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(SALIDA, index=False)
    print(tabla[["etapa", "mediciones", "ms_media", "ms_mediana", "ms_p95", "fps"]].to_string(index=False))

    # Control: lo que queda fuera de los cronómetros (armar listas, el bucle) tiene que ser poco.
    total, cronometrado = sum(tiempos["Total por imagen"]), sum(tiempos["_cronometrado"])
    print(f"\nControl: las etapas suman el {100 * cronometrado / total:.1f} % del tiempo total por imagen")
    print(f"Patentes detectadas por pasada: {len(tiempos['Total por patente']) // PASADAS} en {len(imagenes)} imágenes")
    print(f"{SALIDA.relative_to(AQUI)}")


if __name__ == "__main__":
    main()
