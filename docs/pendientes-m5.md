# Pendiente: volver a correr en la Mac M5 (Martín)

El protocolo de evaluación (DE02) pide que todos los números del paper salgan de la misma máquina, la Mac M5.
Estas mediciones se hicieron en la M4 de Gonzalo, con sus pesos de YOLO26n, porque los de la M5 están en la
máquina de Martín. En el paper quedan marcadas en rojo hasta que se repitan.

**Antes de empezar:**

- Traer la rama `prototipo/mockup-pipeline` (tiene los scripts nuevos).
- Tener en `prototipo/modelos/` los pesos de la M5: `yolo26n_patentes.pt` y su `.json` (umbral 0,40). Son
  los mismos que usó DE07.
- Tener los datasets en `prototipo/datos_entrenamiento/`: `dataset_patentes/` (el split) y `crudos/obs9r/`
  (de ahí sale el texto de cada patente para el OCR). Los arma `notebooks/01_dataset.ipynb`.

Correr desde `prototipo/`, con la Mac **enchufada** y **sin modo de bajo consumo**, y commitear los CSV que
cambien:

| Tarea | Comando | Qué actualizar en el paper |
|---|---|---|
| OC05 · latencia del OCR | `.venv/bin/python herramientas/evaluar_ocr.py` | Columna ms de la tabla de OCR (III-B). La exactitud no debería cambiar |
| PI12 · latencia por etapa | `caffeinate -is .venv/bin/python herramientas/medir_latencia_etapas.py` | Tabla de latencia por etapa (III-C), la conclusión 6 y el resumen (los 33 ms y los 30 cuadros por segundo) |
| DE11 · errores del detector | `.venv/bin/python herramientas/analizar_errores.py` | Conteos por causa y figura de errores (III-D). Las causas ya revisadas se reusan solas (se emparejan por foto, tipo y caja). Los errores nuevos se listan al final de la salida: mirarlos en `resultados/errores_detector_test.png`, agregar una fila por cada uno a `datos/errores/causas_de11.csv` (foto, tipo, caja, causa, detalle) y volver a correr. Si algún ejemplo de la figura ya no es error con estos pesos, el script avisa: cambiarlo en `EJEMPLOS_DETECTOR` |

Antes de correr OC05 y DE11 hacen falta los recortes del OCR:
`.venv/bin/python herramientas/armar_recortes_ocr.py` (necesita los datasets crudos en `datos_entrenamiento/crudos/`).

Cuando esté hecho, borrar este archivo y sacar los `\pendiente{...repetir en la M5}` de `paper/main.tex`.
