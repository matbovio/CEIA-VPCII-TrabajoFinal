# DE02 · Definir el protocolo de evaluación

- **Estado de la spec:** lista (falta el visto bueno de un segundo integrante, ver AGENTS.md)
- **Responsable:** Martin
- **Horas estimadas:** 1,5

## Objetivo

Dejar escrito cómo se evalúan los detectores: qué se decide con validación, cuándo y cómo se usa el test, y cómo
se calcula cada métrica. Así los números de todos los modelos son comparables y defendibles. Hasta ahora el
protocolo vivía repartido en los notebooks 02 y 03.

## Depende de

- `DT05`: el split 620/133/134 y `prototipo/datos/split/manifiesto.csv`.
- `DE04` y `DE05`: lo que ya hacen `prototipo/notebooks/02_yolo26.ipynb` y `03_faster_rcnn.ipynb` para elegir
  la época y el umbral.

## Entradas

- Los dos notebooks y las bitácoras de DT05, DE04 y DE05.

## Salidas

- `docs/protocolo-evaluacion.md`: el protocolo.
- `docs/decisiones.md`: una entrada con las reglas nuevas, las que no estaban en ningún notebook.

## Criterios de aceptación

- [x] El protocolo dice qué se decide con validación, cómo se usa el test y cómo se calcula cada métrica: mAP50,
      mAP50-95, precisión, recall, F1 con el umbral elegido y latencia.
- [x] Coincide con lo que hacen los notebooks 02 y 03. Lo nuevo queda explicado en `decisiones.md`: el uso del
      test, el umbral de la línea base, el margen de ruido y la regla de una sola máquina.
- [ ] Un segundo integrante (Gonzalo o Matías) lo aprobó. Es un contrato entre tareas (AGENTS.md).

## Cómo verificar

Leer `docs/protocolo-evaluacion.md` al lado de las celdas marcadas con 🔎 en los notebooks 02 y 03.

## Fuera de alcance

- Las métricas del OCR (OC05) y la evaluación de punta a punta sobre video (PI06).
- Implementar el script de evaluación (DE07).

## Bitácora

- **Qué se hizo:** se pasó a un documento lo que hacían los notebooks 02 y 03, y se completó lo que no estaba
  definido.
- **Decisiones y por qué:**
  - **El test se abre solo con el script de DE07, una vez por modelo terminado.** El notebook 02 ya lo decía.
    Ahora queda escrito qué pasa si hay que volver a evaluar: se informan los dos números.
  - **El umbral de la línea base también se elige en validación.** La app usaba 0,40 sin haberlo elegido así, y
    compararla con un umbral elegido con otro criterio sería injusto para los modelos propios.
  - **Si una diferencia no supera la mayor variación entre corridas equivalentes, no se presenta como mejora.**
    Hoy son 0,031 de mAP50-95: lo que separó a YOLO26n entrenado en la M4 y en la M5 con la misma semilla. Al
    principio había puesto 0,02, a partir de Faster R-CNN, pero la corrida de YOLO26 en la M5 mostró que el ruido
    es mayor. Con una sola corrida por modelo, no se puede afirmar más.
  - **Todo en la misma máquina, la Mac M5.** Así las diferencias de latencia y de entrenamiento no pueden venir
    del hardware.
  - **El umbral en el borde de la grilla se usa igual y se informa.** En Faster R-CNN el F1 casi no cambia entre
    0,85 y 0,95, así que ampliar la grilla no cambia la comparación.
- **Problemas encontrados:** ninguno.
- **Resultados:** no aplica. Es un documento y no genera números.
- **Pendientes que quedaron:** el visto bueno de Gonzalo o de Matías.
