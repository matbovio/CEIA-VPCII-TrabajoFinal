# Protocolo de evaluación del detector

Cómo se separan los datos, qué se decide con cada parte y cómo se calcula cada número de la comparación entre
detectores. Lo define la tarea DE02. Si algo de esto cambia, se anota en `decisiones.md` y se vuelven a correr
los modelos afectados.

## 1. Los conjuntos

| Conjunto | Fotos | Para qué se usa |
|---|---|---|
| Entrenamiento (train) | 620 | Ajustar los pesos |
| Validación (val) | 133 (158 patentes) | Todas las decisiones: época, umbral, aumento, variante |
| Prueba pública (test) | 134 | Solo los números finales del paper |
| Prueba propia | La arman DT07 y DT08 | Los números finales con nuestras propias fotos y videos |

- El split es 70/15/15 por dataset, con semilla 42. Antes de separar, se sacan las fotos repetidas (hash
  perceptual de 256 bits a 15 o menos), así una misma foto no puede quedar en train y en test. Lo arma
  `prototipo/notebooks/01_dataset.ipynb` y la lista queda en `prototipo/datos/split/manifiesto.csv`.
- Validación y prueba tienen solo patentes argentinas.

## 2. Qué se decide con validación

Cada decisión que se toma mirando validación queda marcada con 🔎 en el notebook que la toma.

- **La época:** la de mayor mAP50-95 en validación.
- **El umbral de confianza:** el de mayor F1 en validación, con IoU ≥ 0,5.
  - Se prueban umbrales de 0,05 a 0,95, de a 0,05.
  - Si el mejor cae en un borde de esa grilla, se usa igual y se informa.
  - La línea base (YOLOv9 de terceros) no se entrena, pero su umbral también se elige así.
- **Con o sin aumento, y qué variante de cada modelo:** se elige por el mAP50-95 en validación.

## 3. El test

- Se abre solo con el script de DE07 (`prototipo/herramientas/evaluar_detectores.py`). Ningún notebook lo lee.
- Se evalúa una vez por modelo terminado, es decir, con la época y el umbral ya fijados en validación.
- Mirando el test no se elige nada: ni el modelo, ni el umbral, ni la época.
- Si después de evaluar en test hay que cambiar un modelo, por ejemplo porque apareció un error, se vuelve a
  evaluar. En el paper se informan los dos números y el motivo.

## 4. Las métricas del detector

| Métrica | Cómo se calcula |
|---|---|
| mAP50 y mAP50-95 | Con las funciones de Ultralytics (`box_iou` y `ap_per_class`), sobre todas las cajas con confianza ≥ 0,001 y hasta 300 por imagen, como hace `YOLO.val`. La curva se integra en 101 puntos, así que unas predicciones perfectas dan 0,995 |
| Precisión y recall (`*_val.csv`, `*_test.csv`) | Las que da `ap_per_class`: el punto de la curva con mejor F1, igual que `YOLO.val` |
| Precisión, recall y F1 con el umbral elegido | Cajas con confianza ≥ umbral. De la más confiable a la menos, cada caja predicha se empareja con una caja real todavía libre si el IoU es ≥ 0,5. Así salen los verdaderos positivos, los falsos positivos y las patentes sin detectar |
| Latencia | Con `prototipo/herramientas/medir_latencia.py` (DE08). Todos los modelos en la misma máquina, con 10 imágenes de calentamiento y 3 pasadas por validación. Se informan la media, la mediana, el percentil 95 y los FPS de la detección completa: preparar la imagen, correr el modelo y filtrar |

## 5. Cómo se leen las diferencias

- **Una sola corrida por modelo.** No da el tiempo para repetir cada entrenamiento con varias semillas.
- **Una diferencia de mAP50-95 que no supera la mayor variación vista entre corridas equivalentes no se presenta
  como mejora.** Hoy esa variación es de 0,031. YOLO26n, con el mismo código, los mismos datos y la misma semilla,
  dio 0,669 en validación en la M4 (DE04, commit `13d7b00`) y 0,638 en la M5 (`prototipo/resultados/yolo26n_val.csv`).
  En Faster R-CNN, el mAP50-95 varió hasta 0,017 entre dos épocas seguidas (DE05). Si aparece una variación mayor,
  el margen se actualiza.
- **Todos los modelos se entrenan y se miden en la misma máquina,** una Mac con chip Apple M5. Así una
  diferencia no puede venir del hardware. Cada CSV anota el dispositivo.

## 6. Fuera de este protocolo

- Las métricas del OCR (OC05): patente completa correcta y error por carácter.
- La evaluación de punta a punta sobre video (PI06).
