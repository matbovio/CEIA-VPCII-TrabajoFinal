"""Evalúa los motores de OCR sobre los recortes con texto real (tarea OC05).

Cada motor lee cada recorte una sola vez. Con esa misma lectura se calculan las dos variantes:
  - sin corrección: el texto crudo pasa solo por `limpiar` (mayúsculas, solo letras y números);
  - con corrección: el texto crudo pasa por `normalizar`, que lo encaja en un formato argentino y
    corrige caracteres parecidos. Si no encaja, la lectura es "no confiable".

Métricas, por motor y variante:
  - correctas: el texto que queda es igual al real, carácter por carácter;
  - CER: distancia de edición / largo del texto real, promediada (metricas_ocr.py);
  - no confiables: solo con corrección. Cuentan como error en "correctas", pero se informan aparte;
  - latencia: ms por recorte en CPU, con 10 recortes de calentamiento (la lectura completa del motor).

No se ajusta nada mirando estos números (ver la spec de OC05).

Uso (desde prototipo/):  .venv/bin/python herramientas/evaluar_ocr.py
Deja resultados/evaluacion_ocr.csv y resultados/evaluacion_ocr_detalle.csv.
"""

import csv
import platform
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))

from metricas_ocr import cer  # noqa: E402
from ocr import OcrEasy, OcrFastPlate  # noqa: E402
from postproceso import limpiar, normalizar  # noqa: E402

RECORTES_CSV = AQUI / "datos" / "ocr" / "recortes.csv"
RECORTES = AQUI / "datos_entrenamiento" / "recortes_ocr"
SALIDA = AQUI / "resultados" / "evaluacion_ocr.csv"
SALIDA_DETALLE = AQUI / "resultados" / "evaluacion_ocr_detalle.csv"
CALENTAMIENTO = 10
VALIDOS = {"ok", "corregido"}


def equipo() -> str:
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return platform.processor()


def leer_recortes() -> list[dict]:
    with open(RECORTES_CSV, newline="") as f:
        filas = [r for r in csv.DictReader(f) if r["estado"] in VALIDOS]
    for fila in filas:
        fila["imagen"] = cv2.imread(str(RECORTES / f"{fila['recorte']}.png"))
        if fila["imagen"] is None:
            raise FileNotFoundError(f"falta el recorte {fila['recorte']}: correr herramientas/armar_recortes_ocr.py")
    return filas


def evaluar_motor(motor, filas: list[dict]) -> list[dict]:
    for fila in filas[:CALENTAMIENTO]:
        motor(fila["imagen"])
    detalle = []
    for fila in filas:
        inicio = time.perf_counter()
        lectura = motor(fila["imagen"])
        ms = (time.perf_counter() - inicio) * 1000

        real = fila["texto"]
        sin_correccion = limpiar(lectura.texto_crudo)
        con_correccion, formato = normalizar(lectura.texto_crudo)
        detalle.append(dict(
            motor=motor.nombre, recorte=fila["recorte"], fuente=fila["fuente"], split=fila["split"],
            real=real, crudo=lectura.texto_crudo, sin_correccion=sin_correccion,
            con_correccion=con_correccion or "", formato=formato or "",
            acierto_sin=sin_correccion == real, acierto_con=con_correccion == real,
            no_confiable=con_correccion is None,
            cer_sin=cer(sin_correccion, real),
            # Si la corrección no encontró formato, se mide sobre el texto limpio.
            cer_con=cer(con_correccion if con_correccion is not None else sin_correccion, real),
            confianza=round(lectura.confianza, 4), ms=round(ms, 2),
        ))
    return detalle


def resumir(detalle: pd.DataFrame, conjunto: str) -> list[dict]:
    filas = []
    for motor, d in detalle.groupby("motor", sort=False):
        for variante, sufijo in (("sin corrección", "sin"), ("con corrección", "con")):
            filas.append(dict(
                motor=motor, variante=variante, conjunto=conjunto, patentes=len(d),
                correctas=int(d[f"acierto_{sufijo}"].sum()),
                correctas_pct=round(100 * d[f"acierto_{sufijo}"].mean(), 1),
                cer=round(d[f"cer_{sufijo}"].mean(), 4),
                no_confiables_pct=round(100 * d["no_confiable"].mean(), 1) if sufijo == "con" else None,
                # Lecturas que dan una patente con formato válido pero equivocada: las que podrían
                # dejar pasar a quien no debe.
                equivocadas_con_formato=int((~d["acierto_con"] & ~d["no_confiable"]).sum()) if sufijo == "con" else None,
                ms_media=round(d["ms"].mean(), 1), ms_mediana=round(d["ms"].median(), 1),
                ms_p95=round(float(np.percentile(d["ms"], 95)), 1),
            ))
    return filas


def main() -> None:
    filas = leer_recortes()
    chip = equipo()
    print(f"{len(filas)} recortes | {chip}")

    detalle = []
    for crear in (OcrEasy, OcrFastPlate):
        motor = crear()
        print(f"Evaluando {motor.nombre}...")
        detalle += evaluar_motor(motor, filas)
    detalle = pd.DataFrame(detalle)

    resumen = resumir(detalle, "todo DT10")
    test = detalle[detalle["split"] == "test"]
    if len(test):
        resumen += resumir(test, "test público")
    resumen = pd.DataFrame(resumen)
    resumen["equipo"] = chip

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    resumen.to_csv(SALIDA, index=False)
    detalle.to_csv(SALIDA_DETALLE, index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(resumen.drop(columns=["equipo"]).to_string(index=False))
    print(f"\n{SALIDA.relative_to(AQUI)} | {SALIDA_DETALLE.relative_to(AQUI)}")


if __name__ == "__main__":
    main()
