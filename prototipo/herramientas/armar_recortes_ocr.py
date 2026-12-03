"""Arma el set de recortes con su texto real para evaluar el OCR (tarea DT10, etapa 1).

obs9r es el único dataset que trae el texto de cada patente: cada etiqueta se llama como la patente
(por ejemplo, la clase "AA021ID"). Al armar el split (DT05) las etiquetas pasaron a ser todas "patente",
pero el manifiesto guarda de qué foto original de Roboflow viene cada imagen (columna `origen`). Con eso
se recupera el texto, caja por caja, en el mismo orden en que el notebook 01 las escribió.

Cada patente se recorta con `recortar()` del pipeline, con el mismo margen que usa la app.

Las correcciones de la revisión a ojo van en `datos/ocr/revision_obs9r.csv` (una fila por recorte que se
corrige o se marca ilegible). Así la revisión queda en git y el CSV final se puede volver a generar.

Uso (desde prototipo/):  .venv/bin/python herramientas/armar_recortes_ocr.py
Deja:
  datos_entrenamiento/recortes_ocr/*.png   (fuera de git)
  datos/ocr/recortes.csv
  resultados/dt10_grilla_obs9r.png
"""

import csv
import re
import sys
from pathlib import Path

import cv2
import yaml

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))

from pipeline import recortar  # noqa: E402
from postproceso import formato_exacto  # noqa: E402

MANIFIESTO = AQUI / "datos" / "split" / "manifiesto.csv"
DATASET = AQUI / "datos_entrenamiento" / "dataset_patentes"
CRUDOS_OBS9R = AQUI / "datos_entrenamiento" / "crudos" / "obs9r"
REVISION = AQUI / "datos" / "ocr" / "revision_obs9r.csv"

SALIDA_RECORTES = AQUI / "datos_entrenamiento" / "recortes_ocr"
SALIDA_CSV = AQUI / "datos" / "ocr" / "recortes.csv"
SALIDA_GRILLA = AQUI / "resultados" / "dt10_grilla_obs9r.png"

COLUMNAS = ["recorte", "archivo", "fuente", "split", "caja", "texto", "formato", "origen_texto", "estado", "nota"]


def leer_clases(carpeta: Path) -> list[str]:
    with open(carpeta / "data.yaml") as f:
        nombres = yaml.safe_load(f)["names"]
    return list(nombres.values()) if isinstance(nombres, dict) else list(nombres)


def leer_lineas(ruta: Path) -> list[list[str]]:
    return [linea.split() for linea in ruta.read_text().splitlines() if linea.strip()]


def caja_en_pixeles(x, y, w, h, ancho, alto) -> tuple[int, int, int, int]:
    return (round((x - w / 2) * ancho), round((y - h / 2) * alto), round((x + w / 2) * ancho), round((y + h / 2) * alto))


def leer_revision() -> dict[str, dict]:
    if not REVISION.exists():
        return {}
    with open(REVISION, newline="") as f:
        return {fila["recorte"]: fila for fila in csv.DictReader(f)}


def armar_obs9r() -> list[dict]:
    clases = leer_clases(CRUDOS_OBS9R)
    with open(MANIFIESTO, newline="") as f:
        filas = [r for r in csv.DictReader(f) if r["fuente"] == "obs9r"]

    SALIDA_RECORTES.mkdir(parents=True, exist_ok=True)
    salida = []
    for r in sorted(filas, key=lambda r: r["archivo"]):
        # origen = "<split de Roboflow>/<nombre de la imagen>"
        split_rf, nombre = r["origen"].split("/", 1)
        crudas = leer_lineas(CRUDOS_OBS9R / split_rf / "labels" / (Path(nombre).stem + ".txt"))
        nuestras = leer_lineas(DATASET / "labels" / r["split"] / (r["archivo"] + ".txt"))
        if len(crudas) != len(nuestras):
            raise ValueError(f"{r['archivo']}: {len(crudas)} etiquetas originales y {len(nuestras)} en el split")

        ruta_img = next((DATASET / "images" / r["split"]).glob(r["archivo"] + ".*"))
        imagen = cv2.imread(str(ruta_img))
        alto, ancho = imagen.shape[:2]
        for k, (cruda, nuestra) in enumerate(zip(crudas, nuestras), start=1):
            # Las coordenadas tienen que ser las mismas: si no, el orden de las cajas no coincide.
            # El split las guardó con 6 decimales, así que se comparan con esa tolerancia.
            if any(abs(float(a) - float(b)) > 1e-5 for a, b in zip(cruda[1:5], nuestra[1:5])):
                raise ValueError(f"{r['archivo']}: la caja {k} no coincide con la original")
            # Algunas etiquetas traen un espacio ("UFA 770"): se dejan solo letras y números.
            texto = re.sub(r"[^A-Z0-9]", "", clases[int(cruda[0])].upper())
            caja = caja_en_pixeles(*map(float, nuestra[1:5]), ancho, alto)
            recorte = f"{r['archivo']}_{k}"
            cv2.imwrite(str(SALIDA_RECORTES / f"{recorte}.png"), recortar(imagen, caja))
            salida.append(dict(
                recorte=recorte, archivo=r["archivo"], fuente="obs9r", split=r["split"],
                caja=" ".join(map(str, caja)), texto=texto, formato=formato_exacto(texto) or "",
                origen_texto="obs9r", estado="ok", nota="",
            ))
    return salida


def aplicar_revision(filas: list[dict]) -> None:
    revision = leer_revision()
    for fila in filas:
        cambio = revision.get(fila["recorte"])
        if cambio is None:
            continue
        if cambio["texto"] and cambio["texto"] != fila["texto"]:
            fila["nota"] = f"etiqueta original: {fila['texto']}. " + cambio.get("nota", "")
            fila["texto"] = cambio["texto"]
            fila["formato"] = formato_exacto(cambio["texto"]) or ""
        else:
            fila["nota"] = cambio.get("nota", "")
        fila["estado"] = cambio["estado"]


def grilla(filas: list[dict], columnas: int = 6) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n_filas = (len(filas) + columnas - 1) // columnas
    fig, ejes = plt.subplots(n_filas, columnas, figsize=(2.6 * columnas, 1.3 * n_filas), squeeze=False)
    for eje in ejes.flat:
        eje.axis("off")
    for eje, fila in zip(ejes.flat, filas):
        img = cv2.imread(str(SALIDA_RECORTES / f"{fila['recorte']}.png"))
        eje.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        marca = "" if fila["formato"] else "  [sin formato]"
        color = "red" if (not fila["formato"] or fila["estado"] != "ok") else "black"
        eje.set_title(f"{fila['recorte']}\n{fila['texto']}{marca}", fontsize=7, color=color)
    plt.tight_layout()
    SALIDA_GRILLA.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(SALIDA_GRILLA, dpi=80)


def main() -> None:
    filas = armar_obs9r()
    aplicar_revision(filas)

    SALIDA_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(SALIDA_CSV, "w", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS)
        escritor.writeheader()
        escritor.writerows(filas)
    grilla(filas)

    with open(MANIFIESTO, newline="") as f:
        esperadas = sum(int(r["n_patentes"]) for r in csv.DictReader(f) if r["fuente"] == "obs9r")
    por_estado = {}
    for fila in filas:
        por_estado[fila["estado"]] = por_estado.get(fila["estado"], 0) + 1
    print(f"obs9r: {len(filas)} patentes (el manifiesto dice {esperadas}) | por estado: {por_estado}")
    print("Sin formato argentino de auto:", [(f["recorte"], f["texto"]) for f in filas if f["formato"] not in ("auto_viejo", "auto_mercosur")])
    print(f"CSV: {SALIDA_CSV.relative_to(AQUI)} | grilla: {SALIDA_GRILLA.relative_to(AQUI)}")


if __name__ == "__main__":
    main()
