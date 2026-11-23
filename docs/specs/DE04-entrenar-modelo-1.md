# DE04 · Entrenar el modelo 1

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 4

## Objetivo

Entrenamiento completo de la primera arquitectura con el split y el augmentation definidos.

## Depende de

- `DE03`: la prueba de humo del notebook 02.
- `DT06`: sigue en borrador. Mientras tanto, se usa el aumento que trae Ultralytics por defecto: mosaico, escala,
  desplazamiento, espejado y color. DE06 mide cuánto aporta.
- `DE02`: el protocolo en `docs/protocolo-evaluacion.md`. La época y el umbral se eligen con validación, y todos los
  modelos se entrenan en la misma máquina.

## Entradas

- `prototipo/datos_entrenamiento/dataset_patentes/`: 620 fotos de train y 133 de validación. El test no se lee.
- `yolo26n.pt`, YOLO26 nano pre-entrenado en COCO, que se baja solo.

## Salidas

- `prototipo/notebooks/02_yolo26.ipynb` con `ETAPA=completo`.
- `prototipo/resultados/yolo26n_val.csv` y `yolo26n_umbrales_val.csv`.
- `prototipo/resultados/yolo26n_historial.csv`: las curvas por época. Es una copia del `results.csv` de Ultralytics.
- `prototipo/modelos/yolo26n_patentes.pt` y `.json`, con los pesos, el umbral y el tamaño de entrada. Quedan fuera
  de git.

## Criterios de aceptación

- [x] Pesos guardados: `modelos/yolo26n_patentes.pt` es la época con mejor mAP50-95 en validación.
- [x] Curvas de entrenamiento registradas: la pérdida de train y de validación y las métricas por época están en
      `resultados/yolo26n_historial.csv`, y el gráfico en la figura 1 del notebook ejecutado.
- [x] Configuración registrada: la tabla y la celda de configuración del notebook, el `.json` del modelo y el
      `args.yaml` de la corrida, con todos los argumentos de Ultralytics.
- [x] La época y el umbral se eligen con validación, marcados con 🔎 en el notebook. El test no se lee.

## Cómo verificar

Desde `prototipo/`:

```bash
ETAPA=completo caffeinate -is .venv/bin/python herramientas/correr_notebook.py notebooks/02_yolo26.ipynb notebooks corridas/notebook_yolo26
cp corridas/yolo26n/results.csv resultados/yolo26n_historial.csv
```

## Fuera de alcance

- El aumento propio (DT06) y la comparación con y sin aumento (DE06).
- La evaluación en el test (DE07).

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo, más una nueva corrida en la Mac M5. Gonzalo: revisala.

- **Qué se hizo:**
  - Gonzalo armó el notebook 02 y entrenó YOLO26n en una Mac M4.
  - Para cerrar la tarea se volvió a entrenar en la Mac M5, con el mismo notebook, los mismos datos y la misma
    semilla.
- **Decisiones y por qué:**
  - **Los números de `resultados/` pasan a ser los de la M5.** El protocolo (DE02) pide entrenar y medir todo en la
    misma máquina, y los pesos de la M4 no estaban en esta. Sin pesos no se puede medir la latencia (DE08) ni
    evaluar en test (DE07). Los números de la M4 siguen en git, en el commit `13d7b00`.
  - **La configuración de Gonzalo queda tal cual:**
    - Máximo 100 épocas, paciencia 20 y batch 16.
    - Imágenes de 640.
    - Optimizador elegido por Ultralytics: AdamW con tasa 0,002, que baja en línea recta hasta el 1 % en la época
      100.
- **Problemas encontrados:**
  - **La corrida en la M5 dio 0,031 menos de mAP50-95 que la de la M4,** con la misma configuración. MPS no es
    determinista, y las dos corridas tomaron caminos distintos: en la M5 la paciencia cortó en la época 64, y en la
    M4 recién en la 90.
  - Esa diferencia es hoy el margen de ruido del protocolo. Una diferencia más chica entre dos modelos no se
    presenta como mejora (DE02).
  - En la M5 la paciencia cortó con la tasa todavía en el 38 % de la inicial (0,00075 contra 0,002). Pasó lo mismo
    que con Faster R-CNN en DE05. Ahí, terminar de bajar la tasa no cambió el resultado (de 0,593 a 0,598), así que
    no se repitió el entrenamiento.
- **Resultados** (con el comando que los generó):
  - `ETAPA=completo caffeinate -is .venv/bin/python herramientas/correr_notebook.py notebooks/02_yolo26.ipynb notebooks corridas/notebook_yolo26`:
    33,9 minutos en la GPU de la M5, con corte por paciencia en la época 64.
  - En validación (`resultados/yolo26n_val.csv`, la época 44): mAP50 0,901, mAP50-95 0,638, precisión 0,952 y
    recall 0,867.
  - Con el umbral elegido, 0,40 (`resultados/yolo26n_umbrales_val.csv`): 139 aciertos, 7 falsos positivos y 19
    patentes sin detectar. F1 0,915. 20 de las 133 fotos de validación tienen algún error.
  - En la M4 (commit `13d7b00`): mAP50 0,897 y mAP50-95 0,669 en la época 70 de 90, 54,2 minutos y umbral 0,55.
- **Pendientes que quedaron:**
  - Volver a entrenar con el aumento propio cuando esté DT06.
  - Si se quieren números más firmes, entrenar varias semillas. Hoy no da el tiempo (ver DE02).
