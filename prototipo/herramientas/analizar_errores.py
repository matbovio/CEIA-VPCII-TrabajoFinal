"""Lista los errores del detector en la partición de prueba, para agruparlos por causa (tarea DE11).

Reusa el código de evaluar_detectores.py (DE07): la misma carga del test y el mismo emparejamiento
(cajas de la más confiable a la menos, IoU >= 0,5). Así los errores son exactamente los que cuenta la tabla.

- Falso positivo: una caja predicha que no se empareja con ninguna real.
- Falso negativo: una caja real que no se emparejó con ninguna predicha.

Si existe datos/errores/causas_de11.csv (la causa de cada error, puesta a ojo), la suma al CSV y cuenta los
errores por causa. Las causas se emparejan por foto, tipo y caja (IoU >= 0,5), no por número de error: así
sirven aunque se corra con otros pesos. Los errores nuevos, que no tienen causa, se listan al final para
revisarlos a mano y agregarlos al CSV.

Uso (desde prototipo/):  .venv/bin/python herramientas/analizar_errores.py
Deja resultados/errores_detector_test.csv y resultados/errores_detector_test.png.
"""

import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI / "herramientas"))

from evaluar_detectores import DATOS, Yolo26, cargar, iou  # noqa: E402

CAUSAS = AQUI / "datos" / "errores" / "causas_de11.csv"
SALIDA_CSV = AQUI / "resultados" / "errores_detector_test.csv"
SALIDA_GRILLA = AQUI / "resultados" / "errores_detector_test.png"
FIGURA_PAPER = AQUI.parent / "paper" / "figuras" / "errores.png"

# Ejemplos elegidos para el paper: uno o dos por causa principal (ver causas_de11.csv).
# Se identifican por (foto, tipo de error), no por número: con otros pesos los números cambian.
EJEMPLOS_DETECTOR = [
    ("xenon__00045.jpg", "falso positivo"),  # etiqueta mal hecha: una caja para cinco patentes
    ("xenon__00225.jpg", "falso negativo"),  # etiqueta mal hecha: la caja cubre el auto
    ("obs9r__00031.jpg", "falso positivo"),  # patente sin etiquetar
    ("xenon__00628.jpg", "falso negativo"),  # patente lejana: 27 px en una foto de 3024 px
    ("xenon__00430.jpg", "falso negativo"),  # patente de costado
    ("xenon__00333.jpg", "falso negativo"),  # patente oscura
]
# Errores de fast-plate-ocr (OC05), con su recorte: (recorte, real, leído).
EJEMPLOS_OCR = [("obs9r__00030_1", "JZW304", "JZM304"), ("obs9r__00015_1", "EJK560", "EJK568")]
RECORTES_OCR = AQUI / "datos_entrenamiento" / "recortes_ocr"


def asignar_causas(tabla: pd.DataFrame, causas: pd.DataFrame) -> pd.DataFrame:
    """Le pone a cada error la causa de la revisión a ojo: misma foto, mismo tipo y caja con IoU >= 0,5."""
    tabla = tabla.copy()
    tabla["causa"], tabla["detalle"] = None, None
    for i, e in tabla.iterrows():
        caja = [float(v) for v in e["caja"].split()]
        candidatas = causas[(causas["imagen"] == e["imagen"]) & (causas["tipo"] == e["tipo"])]
        mejor = max(((iou(caja, [float(v) for v in c["caja"].split()]), c) for _, c in candidatas.iterrows()),
                    key=lambda t: t[0], default=(0.0, None))
        if mejor[0] >= 0.5:
            tabla.at[i, "causa"], tabla.at[i, "detalle"] = mejor[1]["causa"], mejor[1]["detalle"]
    return tabla


def errores_de_imagen(nombre, reales, cajas, confianzas, umbral) -> list[dict]:
    """Mismo emparejamiento que contar() de evaluar_detectores.py, pero devolviendo cada error."""
    elegidas = [(conf, c) for conf, c in sorted(zip(confianzas, cajas), key=lambda t: -t[0]) if conf >= umbral]
    usadas, errores = set(), []
    for conf, c in elegidas:
        mejor_iou, k = max([(iou(c, r), k) for k, r in enumerate(reales) if k not in usadas], default=(0, None))
        if mejor_iou >= 0.5:
            usadas.add(k)
        else:
            # El mejor IoU contra cualquier real (usada o no) dice si fue una caja mal ajustada o algo inventado.
            iou_cualquiera = max([iou(c, r) for r in reales], default=0.0)
            errores.append(dict(imagen=nombre, tipo="falso positivo", caja=c, confianza=round(float(conf), 3),
                                mejor_iou=round(iou_cualquiera, 3)))
    for k, r in enumerate(reales):
        if k not in usadas:
            # La predicción (aun bajo el umbral) que más se le acerca: ayuda a ver si fue el umbral o el modelo.
            cerca = max([(iou(c, r), conf) for c, conf in zip(cajas, confianzas)], default=(0.0, 0.0))
            errores.append(dict(imagen=nombre, tipo="falso negativo", caja=r, confianza=round(float(cerca[1]), 3),
                                mejor_iou=round(cerca[0], 3)))
    return errores


def main() -> None:
    modelo = Yolo26("yolo26n_patentes.json", "cpu")
    muestras = cargar(DATOS, "test")
    print(f"{len(muestras)} fotos de prueba | pesos {modelo.pesos} | umbral {modelo.umbral}")

    errores, imagenes = [], {}
    for nombre, imagen, reales in muestras:
        cajas, confianzas = modelo(imagen)
        nuevos = errores_de_imagen(nombre, reales, cajas, confianzas, modelo.umbral)
        for e in nuevos:
            x1, y1, x2, y2 = e["caja"]
            e["ancho_px"], e["alto_px"] = round(float(x2 - x1)), round(float(y2 - y1))
            e["ancho_imagen"] = imagen.shape[1]
            imagenes[nombre] = (imagen, reales, [c for c, conf in zip(cajas, confianzas) if conf >= modelo.umbral])
        errores += nuevos

    tabla = pd.DataFrame(errores)
    tabla.insert(0, "error", [f"e{k:02d}" for k in range(1, len(tabla) + 1)])
    tabla["caja"] = tabla["caja"].apply(lambda c: " ".join(str(round(float(v))) for v in c))
    if CAUSAS.exists():
        tabla = asignar_causas(tabla, pd.read_csv(CAUSAS))
    tabla["pesos"], tabla["umbral"] = modelo.pesos, modelo.umbral
    SALIDA_CSV.parent.mkdir(exist_ok=True)
    tabla.to_csv(SALIDA_CSV, index=False)

    print(tabla["tipo"].value_counts().to_string())
    if "causa" in tabla:
        print("\nPor causa:\n" + tabla.groupby(["tipo", "causa"]).size().to_string())
        sin_causa = tabla[tabla["causa"].isna()]
        if len(sin_causa):
            print(f"\n{len(sin_causa)} errores sin causa (nuevos con estos pesos): revisarlos en la grilla y "
                  f"agregarlos a {CAUSAS.relative_to(AQUI)}")
            print(sin_causa[["error", "imagen", "tipo", "caja", "confianza"]].to_string(index=False))
    grilla(tabla, imagenes)
    if "causa" in tabla:
        figura_paper(tabla, imagenes)
    print(f"\n{SALIDA_CSV.relative_to(AQUI)} | {SALIDA_GRILLA.relative_to(AQUI)}")


def ventana(img, caja: str, factor: float) -> tuple[int, int, int, int]:
    """La zona alrededor de una caja: `factor` veces su lado mayor, sin salirse de la imagen."""
    x1, y1, x2, y2 = map(int, caja.split())
    m = max(x2 - x1, y2 - y1) * factor
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    return (int(max(0, cx - m)), int(max(0, cy - m)), int(min(img.shape[1], cx + m)), int(min(img.shape[0], cy + m)))


def zoom_con_cajas(imagen, caja: str, factor: float, reales, predichas):
    """Recorta la zona del error y dibuja las cajas encima, con un grosor acorde al recorte (no a la foto)."""
    a, b, c, d = ventana(imagen, caja, factor)
    recorte = imagen[b:d, a:c].copy()
    grosor = max(1, (c - a) // 120)
    for cajas, color in ((reales, (0, 200, 0)), (predichas, (0, 0, 255))):
        for x1, y1, x2, y2 in cajas:
            cv2.rectangle(recorte, (int(x1 - a), int(y1 - b)), (int(x2 - a), int(y2 - b)), color, grosor)
    return recorte


def figura_paper(tabla: pd.DataFrame, imagenes: dict) -> None:
    """Figura del paper: ejemplos del detector con su causa y dos errores del OCR."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    paneles = len(EJEMPLOS_DETECTOR) + len(EJEMPLOS_OCR)
    fig, ejes = plt.subplots(1, paneles, figsize=(1.9 * paneles, 2.2))
    letras = "abcdefghij"
    for k, (eje, (foto, tipo)) in enumerate(zip(ejes, EJEMPLOS_DETECTOR)):
        filas = tabla[(tabla["imagen"] == foto) & (tabla["tipo"] == tipo)]
        if filas.empty:
            print(f"Ojo: con estos pesos no hay {tipo} en {foto}; elegir otro ejemplo en EJEMPLOS_DETECTOR")
            continue
        e = filas.iloc[0]
        imagen, reales, predichas = imagenes[e["imagen"]]
        # Las cajas reales enormes (etiqueta mal hecha) se ven mejor con toda la foto.
        recorte = zoom_con_cajas(imagen, e["caja"], 1.5 if e["ancho_px"] > 100 else 3, reales, predichas)
        eje.imshow(cv2.cvtColor(recorte, cv2.COLOR_BGR2RGB))
        eje.set_title(f"({letras[k]}) {e['causa']}", fontsize=7, wrap=True)
    for k, (eje, (recorte, real, leido)) in enumerate(zip(ejes[len(EJEMPLOS_DETECTOR):], EJEMPLOS_OCR),
                                                     start=len(EJEMPLOS_DETECTOR)):
        img = cv2.imread(str(RECORTES_OCR / f"{recorte}.png"))
        eje.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        eje.set_title(f"({letras[k]}) OCR: {real}\nleído {leido}", fontsize=7)
    for eje in ejes:
        eje.axis("off")
    plt.tight_layout()
    FIGURA_PAPER.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(FIGURA_PAPER, dpi=200, bbox_inches="tight")
    print(f"Figura del paper: {FIGURA_PAPER}")


def grilla(tabla: pd.DataFrame, imagenes: dict, columnas: int = 5) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    filas = (len(tabla) + columnas - 1) // columnas
    fig, ejes = plt.subplots(filas, columnas, figsize=(3.4 * columnas, 2.8 * filas), squeeze=False)
    for eje in ejes.flat:
        eje.axis("off")
    for eje, (_, e) in zip(ejes.flat, tabla.iterrows()):
        imagen, reales, predichas = imagenes[e["imagen"]]
        eje.imshow(cv2.cvtColor(zoom_con_cajas(imagen, e["caja"], 1.5, reales, predichas), cv2.COLOR_BGR2RGB))
        titulo = f"{e['error']} {e['tipo']}\n{e['imagen'][:18]} conf {e['confianza']} IoU {e['mejor_iou']}"
        if isinstance(e.get("causa"), str):
            titulo += f"\n{e['causa']}"
        eje.set_title(titulo, fontsize=7)
    plt.tight_layout()
    plt.savefig(SALIDA_GRILLA, dpi=80)


if __name__ == "__main__":
    main()
