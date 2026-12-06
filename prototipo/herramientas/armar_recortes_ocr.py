"""Arma el set de recortes con su texto real para evaluar el OCR (tarea DT10, etapas 1 y 2).

obs9r es el único dataset que trae el texto de cada patente: cada etiqueta se llama como la patente
(por ejemplo, la clase "AA021ID"). Al armar el split (DT05) las etiquetas pasaron a ser todas "patente",
pero el manifiesto guarda de qué foto original de Roboflow viene cada imagen (columna `origen`). Con eso
se recupera el texto, caja por caja, en el mismo orden en que el notebook 01 las escribió.

Cada patente se recorta con `recortar()` del pipeline, con el mismo margen que usa la app.

Las correcciones de la revisión a ojo van en `datos/ocr/revision_obs9r.csv` (una fila por recorte que se
corrige o se marca ilegible). Así la revisión queda en git y el CSV final se puede volver a generar.

Etapa 2: las patentes del test que no son de obs9r (xenon y 8aydr) no traen texto, así que se transcriben a
mano. El script arma una planilla (`datos/ocr/transcribir_test.csv`) con una fila por patente y unas hojas con
los recortes numerados (`salidas/transcribir/`). En la planilla se completa `texto` y `estado`:
  ok        se lee la patente completa: `texto` es lo que dice, solo letras y números (ej. AB123CD);
  ilegible  no se puede leer entera (lejos, borrosa, tapada): `texto` queda vacío;
  excluida  no es una patente de auto argentina (moto, extranjera): `texto` vacío y el motivo en `nota`.
La planilla no se pisa si ya existe: se pueden completar de a partes y volver a correr. Las filas con `estado`
vacío quedan afuera hasta que se completen.

Uso (desde prototipo/):  .venv/bin/python herramientas/armar_recortes_ocr.py
Deja:
  datos_entrenamiento/recortes_ocr/*.png   (fuera de git)
  datos/ocr/recortes.csv
  datos/ocr/transcribir_test.csv           (la planilla de la etapa 2)
  salidas/transcribir/hoja_*.png           (los recortes numerados, fuera de git)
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
PLANILLA = AQUI / "datos" / "ocr" / "transcribir_test.csv"
HOJAS = AQUI / "salidas" / "transcribir"
COLUMNAS_PLANILLA = ["numero", "recorte", "archivo", "fuente", "caja", "ancho_px", "texto", "estado", "nota"]
ESTADOS_PLANILLA = {"ok", "ilegible", "excluida"}
POR_HOJA = 20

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


def armar_test_sin_texto() -> list[dict]:
    """Recorta las patentes del test que no son de obs9r. Devuelve una fila de planilla por patente."""
    with open(MANIFIESTO, newline="") as f:
        filas = [r for r in csv.DictReader(f) if r["split"] == "test" and r["fuente"] != "obs9r"]
    SALIDA_RECORTES.mkdir(parents=True, exist_ok=True)
    salida = []
    for r in sorted(filas, key=lambda r: r["archivo"]):
        ruta_img = next((DATASET / "images" / "test").glob(r["archivo"] + ".*"))
        imagen = cv2.imread(str(ruta_img))
        alto, ancho = imagen.shape[:2]
        for k, linea in enumerate(leer_lineas(DATASET / "labels" / "test" / (r["archivo"] + ".txt")), start=1):
            caja = caja_en_pixeles(*map(float, linea[1:5]), ancho, alto)
            recorte = f"{r['archivo']}_{k}"
            cv2.imwrite(str(SALIDA_RECORTES / f"{recorte}.png"), recortar(imagen, caja))
            salida.append(dict(recorte=recorte, archivo=r["archivo"], fuente=r["fuente"],
                               caja=" ".join(map(str, caja)), ancho_px=caja[2] - caja[0]))
    return salida


def actualizar_planilla(nuevas: list[dict]) -> list[dict]:
    """Crea la planilla o le suma las filas que falten, sin tocar lo que ya se completó."""
    existentes = {}
    if PLANILLA.exists():
        with open(PLANILLA, newline="") as f:
            existentes = {r["recorte"]: r for r in csv.DictReader(f)}
    filas = []
    for k, n in enumerate(nuevas, start=1):
        fila = existentes.get(n["recorte"], {**n, "texto": "", "estado": "", "nota": ""})
        fila["numero"] = k
        filas.append(fila)
    PLANILLA.parent.mkdir(parents=True, exist_ok=True)
    with open(PLANILLA, "w", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS_PLANILLA)
        escritor.writeheader()
        escritor.writerows({c: fila.get(c, "") for c in COLUMNAS_PLANILLA} for fila in filas)
    return filas


def hojas_para_transcribir(filas: list[dict], columnas: int = 4) -> None:
    """Hojas con los recortes numerados, agrandados, para leerlos y completar la planilla."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    HOJAS.mkdir(parents=True, exist_ok=True)
    for vieja in HOJAS.glob("hoja_*.png"):
        vieja.unlink()
    for inicio in range(0, len(filas), POR_HOJA):
        parte = filas[inicio:inicio + POR_HOJA]
        n_filas = (len(parte) + columnas - 1) // columnas
        fig, ejes = plt.subplots(n_filas, columnas, figsize=(4 * columnas, 2.2 * n_filas), squeeze=False)
        for eje in ejes.flat:
            eje.axis("off")
        for eje, fila in zip(ejes.flat, parte):
            img = cv2.imread(str(SALIDA_RECORTES / f"{fila['recorte']}.png"))
            eje.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), interpolation="lanczos")
            hecho = f" -> {fila['texto'] or fila['estado']}" if fila.get("estado") else ""
            eje.set_title(f"#{fila['numero']}  ({fila['ancho_px']} px){hecho}", fontsize=11)
        plt.tight_layout()
        plt.savefig(HOJAS / f"hoja_{inicio // POR_HOJA + 1:02d}.png", dpi=90)
        plt.close(fig)


def transcriptas(planilla: list[dict]) -> list[dict]:
    """Las filas completadas de la planilla, con el formato de recortes.csv."""
    salida, malas = [], []
    for p in planilla:
        estado = p["estado"].strip().lower()
        if not estado:
            continue
        if estado not in ESTADOS_PLANILLA:
            malas.append((p["numero"], p["estado"]))
            continue
        texto = re.sub(r"[^A-Z0-9]", "", p["texto"].upper()) if estado == "ok" else ""
        if estado == "ok" and not texto:
            malas.append((p["numero"], "ok sin texto"))
            continue
        salida.append(dict(
            recorte=p["recorte"], archivo=p["archivo"], fuente=p["fuente"], split="test", caja=p["caja"],
            texto=texto, formato=formato_exacto(texto) or "" if texto else "", origen_texto="transcripto",
            estado=estado, nota=p["nota"],
        ))
    if malas:
        print("Ojo, filas de la planilla mal completadas (número, estado):", malas)
    return salida


def main() -> None:
    filas = armar_obs9r()
    aplicar_revision(filas)

    planilla = actualizar_planilla(armar_test_sin_texto())
    hojas_para_transcribir(planilla)
    del_test = transcriptas(planilla)
    filas += del_test

    SALIDA_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(SALIDA_CSV, "w", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS)
        escritor.writeheader()
        escritor.writerows(filas)
    grilla([f for f in filas if f["fuente"] == "obs9r"])

    with open(MANIFIESTO, newline="") as f:
        esperadas = sum(int(r["n_patentes"]) for r in csv.DictReader(f) if r["fuente"] == "obs9r")
    por_estado = {}
    obs9r = [f for f in filas if f["fuente"] == "obs9r"]
    for fila in obs9r:
        por_estado[fila["estado"]] = por_estado.get(fila["estado"], 0) + 1
    print(f"obs9r: {len(obs9r)} patentes (el manifiesto dice {esperadas}) | por estado: {por_estado}")
    print("Sin formato argentino de auto:", [(f["recorte"], f["texto"]) for f in obs9r if f["formato"] not in ("auto_viejo", "auto_mercosur")])
    print(f"CSV: {SALIDA_CSV.relative_to(AQUI)} | grilla: {SALIDA_GRILLA.relative_to(AQUI)}")
    completas = sum(1 for p in planilla if p["estado"].strip())
    print(f"\nEtapa 2: {len(planilla)} patentes del test para transcribir, {completas} completas, "
          f"{len(planilla) - completas} sin completar")
    por_estado_test = {}
    for f in del_test:
        por_estado_test[f["estado"]] = por_estado_test.get(f["estado"], 0) + 1
    print(f"Del test: {por_estado_test}")
    sin_formato = [(f["recorte"], f["texto"]) for f in del_test if f["estado"] == "ok" and not f["formato"]]
    if sin_formato:
        print("Transcriptas sin formato argentino (revisar):", sin_formato)
    print(f"Planilla: {PLANILLA.relative_to(AQUI)} | hojas: {HOJAS.relative_to(AQUI)}/")


if __name__ == "__main__":
    main()
