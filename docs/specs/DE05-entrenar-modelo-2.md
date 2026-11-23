# DE05 · Entrenar el modelo 2 (Faster R-CNN)

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 4

## Objetivo

Ajustar un Faster R-CNN (dos etapas, torchvision) con el mismo dataset y el mismo criterio de selección
que YOLO26 (DE04). Es la segunda arquitectura de la comparación que pidió el profesor: una etapa contra
dos.

## Depende de

- `DT02`, `DT03`, `DT05`: `prototipo/notebooks/01_dataset.ipynb` deja `datos_entrenamiento/dataset_patentes/`
  en formato YOLO, con una sola clase y un split 620/133/134 hecho con semilla 42.
- `DE03`, `DE04`: `prototipo/notebooks/02_yolo26.ipynb` fija el criterio que se repite acá. La época se
  elige por el mAP50-95 en validación, el umbral de confianza por el mejor F1 en validación (con IoU ≥ 0,5)
  y el test no se toca.
- `DT06` sigue en borrador. Mientras tanto, cada modelo usa un aumento básico (ver decisión 5). DE06 va a
  medir el aumento propio en los dos.
- `DE02` no tiene spec. Se toma como protocolo lo que ya hace el notebook 02, descrito arriba.

## Entradas

- `prototipo/datos_entrenamiento/dataset_patentes/images/{train,val}/` y `labels/{train,val}/`. El test
  no se lee.
- Los pesos de COCO de `torchvision` para `fasterrcnn_resnet50_fpn`, que se bajan solos la primera vez.

## Salidas

- `prototipo/notebooks/03_faster_rcnn.ipynb`: entrenamiento, curvas, elección del umbral y errores en
  validación. Tiene la misma estructura que el 02 y la misma variable `ETAPA` (`humo` o `completo`). Corre
  en la GPU de una Mac (MPS), en Colab (CUDA) o en CPU.
- `prototipo/deteccion.py`: la clase `DetectorFasterRCNN`, detrás del contrato `detect`. El docstring del
  módulo ya la prevé para DE05.
- `prototipo/app.py`: suma Faster R-CNN a la lista de detectores cuando existen sus pesos, igual que hace
  con YOLO26. Son unas pocas líneas, pero tocan un archivo de otra tarea (PI07), así que se avisa acá.
- `prototipo/resultados/faster_rcnn_val.csv` y `faster_rcnn_umbrales_val.csv`, más las versiones `_humo`.
- `prototipo/resultados/faster_rcnn_historial.csv` y `faster_rcnn_humo_historial.csv`: la pérdida y el mAP en
  validación por época, que respaldan las curvas del paper. Se suma `faster_rcnn_40ep_historial.csv`, el del
  primer entrenamiento, que justifica el cambio de la decisión 4.
- `prototipo/modelos/faster_rcnn_patentes.pt` y `.json`, con los pesos, el umbral y el tamaño de entrada.
  Quedan fuera de git.
- `docs/decisiones.md`: una entrada con la variante, el tamaño de entrada y el aumento.

## Decisiones que necesitan visto bueno

1. **Variante: `fasterrcnn_resnet50_fpn`, pre-entrenado en COCO.** Es el Faster R-CNN clásico, con FPN.
   - Se descarta la v2: es más precisa, pero más pesada.
   - Se descarta `mobilenet_v3`: cambiaría dos cosas a la vez, la cantidad de etapas y el backbone.
2. **Tamaño de entrada: lado mayor de 640 px** (`min_size=640`, `max_size=640`), el mismo que YOLO26
   (`IMGSZ = 640`). Se descarta el 800/1333 que trae torchvision por defecto: es más lento y la comparación
   mezclaría resolución con arquitectura.
3. **Métricas con el mismo código que Ultralytics.** El mAP50 y el mAP50-95 se calculan con sus funciones
   (`box_iou` y `ap_per_class` de `ultralytics.utils.metrics`). Las cajas se toman con confianza ≥ 0,001,
   como hace `YOLO.val`. Así, los números de los dos modelos salen de la misma definición.
4. **Entrenamiento:**
   - SGD con momentum 0,9, weight decay 1e-4, batch 4 y tasa de aprendizaje 0,005. Es la receta de
     torchvision (0,02 para batch 16) escalada al batch 4.
   - Una época de calentamiento y después bajada coseno.
   - 15 épocas, sin corte temprano, y la mejor se elige con validación. Faster R-CNN converge en menos
     épocas que YOLO: la receta de torchvision para COCO usa 26.
   - Cambio del 2026-11-23, aprobado por Martin. Al principio decía "máximo 40 épocas, con paciencia 10".
     Ese entrenamiento se cortó en la época 20, con la tasa todavía a la mitad, y quedó por debajo de la
     prueba de humo de 3 épocas. Con 15 épocas, la tasa termina de bajar dentro del entrenamiento.
5. **Aumento: espejado horizontal (0,5) y cambios de brillo, contraste y saturación.** Es lo más parecido
   a lo que usa YOLO26 por defecto, salvo el mosaico, que torchvision no trae. Implementar el mosaico es
   parte de DT06. La diferencia queda anotada en la bitácora y en el paper.

## Criterios de aceptación

- [x] La prueba de humo (`ETAPA=humo`, 3 épocas) corre sin errores y deja `faster_rcnn_humo_val.csv`.
- [x] El entrenamiento completo deja los pesos, el historial por época y la configuración en
      `modelos/faster_rcnn_patentes.json`. El historial tiene la pérdida de train y el mAP50 y el mAP50-95
      en validación.
- [x] La época se elige por el mAP50-95 en validación y el umbral por el mejor F1 en validación. Las dos
      decisiones quedan marcadas con 🔎 en el notebook.
- [x] `faster_rcnn_val.csv` tiene las mismas columnas que `yolo26n_val.csv`, y `faster_rcnn_umbrales_val.csv`
      las mismas que `yolo26n_umbrales_val.csv`.
- [x] Ninguna celda de código lee `images/test` ni `labels/test`.
- [x] Control del cálculo de la métrica: con predicciones iguales a las cajas reales da mAP50 = mAP50-95 = 0,995,
      lo mismo que Ultralytics, que integra la curva en 101 puntos (al escribir la spec decía 1, por error).
      Si están los pesos de YOLO26, la misma función aplicada a YOLO26 coincide con `YOLO.val` (±0,01).
      En esta máquina no están los pesos de YOLO26, así que esa segunda parte no se pudo correr: queda pendiente.
- [x] `DetectorFasterRCNN` respeta el contrato: devuelve `list[Deteccion]`, con las cajas en píxeles de la
      imagen original.
- [x] Los 25 tests que había siguen pasando.

## Cómo verificar

Desde `prototipo/`:

```bash
# Prueba de humo
ETAPA=humo .venv/bin/python herramientas/correr_notebook.py notebooks/03_faster_rcnn.ipynb notebooks corridas/notebook_faster_rcnn_humo

# Entrenamiento completo, en segundo plano
mkdir -p corridas/notebook_faster_rcnn
ETAPA=completo nohup caffeinate -i .venv/bin/python herramientas/correr_notebook.py \
    notebooks/03_faster_rcnn.ipynb notebooks corridas/notebook_faster_rcnn > corridas/notebook_faster_rcnn/log.txt 2>&1 &

# Que ninguna celda de código lea el test
.venv/bin/python -c "import json; c=[''.join(x['source']) for x in json.load(open('notebooks/03_faster_rcnn.ipynb'))['cells'] if x['cell_type']=='code']; print('lee test' if any('test' in s for s in c) else 'ok')"

# Tests
.venv/bin/pytest -q
```

## Fuera de alcance

- Evaluar en test (DE07) y armar la tabla comparativa (DE09).
- Medir la latencia con `herramientas/medir_latencia.py` (DE08).
- Definir y medir el aumento propio (DT06, DE06).
- Otras variantes de Faster R-CNN (v2, MobileNet). Quedan como trabajo futuro si sobra tiempo.

## Bitácora

La completa quien hizo la tarea, al terminar.

- **Qué se hizo:**
  - `notebooks/03_faster_rcnn.ipynb`, con la misma estructura que el 02: entorno, configuración, dataset, modelo,
    cómo se mide, entrenamiento, curvas, modelo elegido, umbral, errores y guardado.
  - `DetectorFasterRCNN` en `deteccion.py`. `app.py` lo ofrece cuando existen sus pesos y arranca con su umbral.
  - Los historiales por época quedan en `resultados/`.
- **Decisiones y por qué:**
  - Las cinco de la spec. La 4 cambió el 2026-11-23: de "máximo 40 épocas, con paciencia 10" a "15 épocas, sin
    corte temprano". El primer entrenamiento se cortó en la época 20 con la tasa en 0,0026, la mitad de la
    inicial.
  - Efecto del cambio: el mAP50-95 en validación pasó de 0,593 a 0,598. Es poco al lado de lo que salta entre
    épocas seguidas: de 0,598 a 0,581 entre la 8 y la 9. El cambio no mejora claramente el modelo, pero se queda:
    el plan de tasa se completa y tarda menos (57 minutos contra 75).
  - La prueba de humo dio 0,611, más que los dos entrenamientos completos. En las épocas 11 a 15, con la tasa
    casi en cero, este entrenamiento dio entre 0,586 y 0,593. Así que la tasa no explica la diferencia, y lo más
    probable es la variación de un set de validación chico (158 patentes). El modelo es el del entrenamiento
    completo, como en YOLO26: la prueba de humo solo comprueba que todo anda, no compite.
  - La prueba de humo no se volvió a correr con la versión final del notebook. Con 3 épocas nunca llegaba a la
    paciencia, así que el código recorre el mismo camino. Su historial se copió de `corridas/faster_rcnn_humo/`.
- **Problemas encontrados:**
  - En MPS, `np.clip` pasaba las cajas a float64 y torch fallaba. Se resolvió convirtiéndolas a float32.
  - La primera prueba de humo quedó colgada 3,5 horas: con la tapa cerrada y a batería, la Mac se durmió. Se
    corre con `caffeinate -is`, enchufada y con la tapa abierta.
  - El umbral elegido es 0,95, el borde de la grilla (de 0,05 a 0,95), la misma del notebook 02. Faster R-CNN da
    confianzas muy cerca de 1. El F1 casi no cambia entre 0,85 y 0,95 (de 0,893 a 0,900). Ampliar la grilla
    cambia el protocolo común con YOLO26, así que se deja para DE02.
  - Algunos errores en validación son de la etiqueta y no del modelo. En `xenon__00354` la caja cubre todo el
    auto. En `xenon__00004` hay una patente legible sin etiquetar, que el modelo encuentra y cuenta como falso
    positivo.
  - Después de entrenar se corrigió un texto de la sección 6 del notebook. Se comprobó celda por celda que el
    código es idéntico al que corrió.
- **Resultados** (con el comando que los generó):
  - Comando, desde `prototipo/`:
    `ETAPA=completo caffeinate -is .venv/bin/python herramientas/correr_notebook.py notebooks/03_faster_rcnn.ipynb notebooks corridas/notebook_faster_rcnn`
  - En validación (`resultados/faster_rcnn_val.csv`): mAP50 0,9005, mAP50-95 0,5982, precisión 0,9337, recall
    0,8608. Época 8 de 15, 56,8 minutos en la GPU de una Mac M5.
  - Con el umbral 0,95 (`resultados/faster_rcnn_umbrales_val.csv`): 135 aciertos, 7 falsos positivos y 23
    patentes sin detectar. Precisión 0,951, recall 0,854, F1 0,900. 21 de las 133 fotos de validación tienen
    algún error.
  - YOLO26n en validación (`resultados/yolo26n_val.csv`): mAP50 0,8973, mAP50-95 0,6691, recall 0,8608. Los dos
    encuentran las patentes casi igual: mismo recall y mAP50 parecido. Las cajas de YOLO26 se ajustan mejor:
    mAP50-95 más alto. Es validación y una sola corrida por modelo: los números del paper salen del test (DE07).
  - Primer entrenamiento, descartado (`resultados/faster_rcnn_40ep_historial.csv`): mAP50-95 0,593 y mAP50
    0,8764 en la época 10 de 20, 75,3 minutos.
  - Prueba de humo (`resultados/faster_rcnn_humo_val.csv`): mAP50-95 0,6105 en la época 3, 9,9 minutos.
  - `pytest -q`: 25 tests pasan.
- **Pendientes que quedaron:**
  - Cruzar la medición con `YOLO.val` cuando estén los pesos de YOLO26. Hay que pedírselos a Gonzalo.
  - Latencia (DE08) y evaluación en el test (DE07).
  - Umbral en el borde de la grilla: se resuelve en DE02.
  - Mosaico y aumento propio: se resuelven en DT06 y DE06.
  - Decidir con el grupo si `xenon__00354` y `xenon__00634` salen de validación.
  - DE05 se adelantó antes de cerrar DT06 y DE02. Si cambian, hay que volver a correr el notebook.
