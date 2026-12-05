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

## Prompt para pasarle a un agente

Si lo corre un agente (Claude Code, Cursor, Codex), Martín le puede pegar esto, abierto en la carpeta del repo:

```text
Necesito volver a correr en esta Mac (Apple M5) tres mediciones que Gonzalo hizo en su M4, para que todos
los números del paper salgan de la misma máquina, como pide docs/protocolo-evaluacion.md.

Antes de empezar, leé AGENTS.md y docs/pendientes-m5.md. Trabajá en la rama prototipo/mockup-pipeline
(hacé git pull). Todo se corre desde prototipo/ con .venv/bin/python.

1. Comprobá lo necesario y frená si falta algo:
   - prototipo/modelos/yolo26n_patentes.pt y yolo26n_patentes.json, con "umbral": 0.4. Si el umbral no es
     0.4, no son los pesos de la M5: avisame.
   - prototipo/datos_entrenamiento/dataset_patentes/ y prototipo/datos_entrenamiento/crudos/obs9r/.
   - Que la Mac esté enchufada y sin modo de bajo consumo (pmset -g batt y pmset -g). Si no, avisame.
2. herramientas/armar_recortes_ocr.py. Tiene que decir 88 patentes de obs9r, 85 ok y 3 excluidas.
3. herramientas/evaluar_ocr.py. La exactitud no depende de la máquina: fast-plate-ocr tiene que dar 80 de
   85 correctas y EasyOCR 8 con corrección. Si da otra cosa, frená y avisame. Lo que cambia es la latencia.
4. caffeinate -is .venv/bin/python herramientas/medir_latencia_etapas.py. Comprobá que las etapas sumen
   cerca del 100 % del total y que salidas/registro.csv tenga las mismas líneas antes y después.
5. herramientas/analizar_errores.py. Los totales de falsos positivos y negativos tienen que coincidir con
   resultados/evaluacion_publico_test.csv (fila yolo26n: fp 19, fn 26).
   - Al final lista los errores sin causa. Para cada uno, mirá la grilla resultados/errores_detector_test.png
     y proponé una causa usando solo las categorías que ya están en datos/errores/causas_de11.csv. No las
     agregues al CSV todavía: mostrame la lista (foto, tipo, caja, causa propuesta, por qué) y esperá que la
     revise.
   - Si avisa que algún ejemplo de la figura ya no es un error, decime cuál y proponé un reemplazo con la
     misma causa.
6. Cuando apruebe las causas, agregalas al CSV y volvé a correr el paso 5.
7. Completá las bitácoras de OC05, PI12 y DE11 (docs/specs/): reemplazá los números de la M4 por los de la
   M5 y dejá anotado el equipo y el comando. No toques paper/main.tex: los números del paper los actualiza
   Gonzalo.
8. Mostrame un resumen con los números nuevos de cada tabla (OCR, latencia por etapa, errores por causa)
   comparados con los de la M4, y frená. El commit lo hago yo después de revisar el diff.
```
