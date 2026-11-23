# DE03 · Prueba de humo del entrenamiento

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 1,5

## Objetivo

Entrenar entre 3 y 5 épocas para validar datos, etiquetas y entorno antes de gastar horas de GPU.

## Depende de

- `DT05`: el split 620/133/134 en `prototipo/datos_entrenamiento/dataset_patentes/`, que deja
  `prototipo/notebooks/01_dataset.ipynb`.
- `SE04`: todavía en borrador. El entorno que se usa es el de `prototipo/requirements.txt`, con Python 3.11.
- `DE01`: las dos arquitecturas, YOLO26 y Faster R-CNN (decisión del 2026-11-18).

## Entradas

- `prototipo/datos_entrenamiento/dataset_patentes/images/{train,val}/` y `labels/{train,val}/`.
- Los pesos de COCO de cada arquitectura, que se bajan solos la primera vez.

## Salidas

- YOLO26: `prototipo/notebooks/02_yolo26.ipynb` con `ETAPA=humo`, que deja `prototipo/resultados/yolo26n_humo_val.csv`
  y `yolo26n_humo_umbrales_val.csv`.
- Faster R-CNN: `prototipo/notebooks/03_faster_rcnn.ipynb` con `ETAPA=humo`, que deja
  `prototipo/resultados/faster_rcnn_humo_val.csv`, `faster_rcnn_humo_umbrales_val.csv` y `faster_rcnn_humo_historial.csv`
  (DE05).
- Los pesos van a `prototipo/modelos/*_humo_patentes.pt` y quedan fuera de git.

## Criterios de aceptación

- [x] Los dos notebooks corren de punta a punta con `ETAPA=humo` y sin errores: entrenamiento, curvas, medición en
      validación, umbral, errores y guardado.
- [x] Las predicciones tienen sentido. En la grilla de errores, las cajas caen sobre las patentes. Los falsos
      positivos son otros rectángulos del auto, como logos, y lo que se escapa son sobre todo patentes en primer plano.
- [x] Ninguna celda de código evalúa sobre el test. El notebook 02 solo cuenta cuántas imágenes tiene.

## Cómo verificar

Desde `prototipo/`:

```bash
ETAPA=humo .venv/bin/python herramientas/correr_notebook.py notebooks/02_yolo26.ipynb notebooks corridas/notebook_yolo26_humo
ETAPA=humo .venv/bin/python herramientas/correr_notebook.py notebooks/03_faster_rcnn.ipynb notebooks corridas/notebook_faster_rcnn_humo
# La grilla de errores queda en corridas/notebook_*_humo/figura_3.png
```

## Fuera de alcance

- Los entrenamientos completos (DE04 y DE05).
- Elegir hiperparámetros: la prueba de humo solo comprueba que todo anda.

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo, más una nueva corrida en la Mac M5. Gonzalo: revisala.

- **Qué se hizo:**
  - Gonzalo armó el notebook 02 con la variable `ETAPA` y corrió la prueba de humo en una Mac M4.
  - En DE05 se sumó la de Faster R-CNN con la misma variable.
  - Para cerrar la tarea se volvió a correr la de YOLO26 en la Mac M5, la misma máquina en la que se entrena y se
    mide todo lo demás.
- **Decisiones y por qué:**
  - Los CSV de humo de YOLO26 se reemplazan por los de la M5. Así, todos los números de `resultados/` salen de la
    misma máquina (ver DE04). Los de la M4 siguen en git, en el commit `13d7b00`.
- **Problemas encontrados:**
  - Con 3 épocas, dos máquinas dan números bastante distintos: mAP50-95 0,514 en la M4 y 0,466 en la M5. MPS no
    es determinista, y en las primeras épocas el modelo todavía cambia mucho. Por eso la prueba de humo sirve para
    ver que todo anda, no para comparar.
  - Faster R-CNN: la primera corrida quedó colgada 3,5 horas porque la Mac se durmió con la tapa cerrada. Se corre
    con `caffeinate -is` (ver DE05).
- **Resultados** (con el comando que los generó):
  - YOLO26n, con `ETAPA=humo .venv/bin/python herramientas/correr_notebook.py notebooks/02_yolo26.ipynb notebooks corridas/notebook_yolo26_humo`:
    1,5 minutos en la M5. En validación, mAP50 0,785 y mAP50-95 0,466 en la época 2 de 3, con umbral 0,20
    (`resultados/yolo26n_humo_val.csv`). 44 de las 133 fotos de validación tienen algún error.
  - Faster R-CNN (DE05): 9,9 minutos, mAP50 0,881 y mAP50-95 0,611 en la época 3 (`resultados/faster_rcnn_humo_val.csv`).
- **Pendientes que quedaron:**
  - SE04 (entorno reproducible) sigue en borrador. Por ahora el entorno es el de `prototipo/requirements.txt`.
