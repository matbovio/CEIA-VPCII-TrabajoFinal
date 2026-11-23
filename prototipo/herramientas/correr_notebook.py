"""Ejecuta un notebook de punta a punta sin abrirlo, y guarda la copia ejecutada y sus figuras.

Sirve para entrenamientos largos: se puede dejar corriendo en segundo plano.

Uso (desde prototipo/):
    ETAPA=completo nohup caffeinate -i .venv/bin/python herramientas/correr_notebook.py \
        notebooks/02_yolo26.ipynb notebooks corridas/notebook_yolo26n > corridas/notebook_yolo26n/log.txt 2>&1 &

- `caffeinate -i` (macOS) evita que la Mac se duerma mientras corre.
- `nohup ... &` hace que siga aunque se cierre la terminal.
"""
import base64
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

notebook, carpeta_trabajo, salida = Path(sys.argv[1]), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
salida.mkdir(parents=True, exist_ok=True)
nb = nbformat.read(notebook, 4)
try:
    NotebookClient(nb, timeout=None, kernel_name="prototipo-patentes",
                   resources={"metadata": {"path": str(carpeta_trabajo)}}).execute()
finally:
    nbformat.write(nb, salida / (notebook.stem + "_ejecutado.ipynb"))
    k = 0
    for celda in nb.cells:
        for o in celda.get("outputs", []):
            if o.get("name") == "stdout":
                print(o["text"], end="")
            elif o.get("output_type") == "error":
                print("ERROR", o["ename"], o["evalue"])
            elif "data" in o:
                if "image/png" in o["data"]:
                    k += 1
                    (salida / f"figura_{k}.png").write_bytes(base64.b64decode(o["data"]["image/png"]))
                    print(f"[figura_{k}.png]")
                elif "text/plain" in o["data"]:
                    print(o["data"]["text/plain"])
