# DE07 · Escribir el script único de evaluación

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 3

## Objetivo

Un solo script que evalúa cualquier modelo sobre el test público y el propio y escribe un CSV. Así todos los números salen del mismo lugar.

## Depende de

- `DE02`: el protocolo en `docs/protocolo-evaluacion.md`. Fija qué se mide, cómo se calcula y que el test se abre
  solo con este script.
- `DE03`: la prueba de humo, que comprobó que los dos notebooks entrenan y guardan bien.
- Los pesos y el umbral de cada modelo, en los `.json` de `prototipo/modelos/` que dejan los notebooks 02 (YOLO26,
  DE04 y DE06) y 03 (Faster R-CNN, DE05). El YOLOv9 base se baja solo.

## Entradas

- Cualquier dataset en formato YOLO, con `images/<split>/` y `labels/<split>/`. Por defecto, el público:
  `prototipo/datos_entrenamiento/dataset_patentes/`, con `val` para el control y `test` para el paper.
- El test propio todavía no existe: lo arman DT07 y DT08. Se evalúa con el mismo script, usando `--datos`.

## Salidas

- `prototipo/herramientas/evaluar_detectores.py`. Es la versión de este repo de `python evaluate.py --weights ...`,
  con las carpetas que usa hoy `prototipo/`. SE03 todavía no definió la estructura final.
- `prototipo/resultados/evaluacion_publico_val.csv`: el control contra los notebooks.
- `prototipo/resultados/evaluacion_publico_test.csv`: los números del paper.
- `prototipo/resultados/yolov9_base_umbrales_val.csv`: el barrido de umbrales de la línea base en validación.
- `prototipo/deteccion.py`: se corrige cómo `DetectorFasterRCNN` achica la imagen (ver la bitácora). La interfaz
  `detect` no cambia.

## Criterios de aceptación

- [x] Un comando genera un CSV en `prototipo/resultados/` con una fila por modelo: mAP50, mAP50-95, precisión y
      recall, más precisión, recall y F1 con el umbral elegido en validación. Anota los pesos, el dispositivo y el
      equipo.
- [x] Evalúa los tres detectores: el YOLOv9 base, YOLO26n y Faster R-CNN. También el YOLO26n sin aumento de DE06,
      cuando están sus pesos. Ese modelo ya está en el catálogo del script, y su fila en el test la agrega DE06.
- [x] Control de la métrica: con predicciones iguales a las cajas reales da 0,995. Si no, se corta.
- [x] Control contra los notebooks: en validación, cada modelo propio da el mismo mAP50 y mAP50-95 que el notebook
      que lo entrenó, con una diferencia de ±0,01 como máximo. Para YOLO26, eso compara con `YOLO.val` y cierra el
      control pendiente de DE05.
- [x] El umbral de la línea base sale de validación, como dice el protocolo, y nunca del test.
- [x] El test se evalúa una vez por modelo terminado, sin tomar ninguna decisión con él.
- [x] Los 25 tests siguen pasando.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python herramientas/evaluar_detectores.py --split val    # control: diferencias contra los notebooks
.venv/bin/python herramientas/evaluar_detectores.py --split test   # una vez, con los modelos terminados
.venv/bin/pytest -q
```

## Fuera de alcance

- El test propio: el script lo soporta, pero las fotos llegan con DT07 y DT08.
- La tabla comparativa final (DE09) y el análisis de errores (DE11).
- La latencia (DE08).

## Bitácora

- **Qué se hizo:**
  - `herramientas/evaluar_detectores.py` mide cualquier detector sobre cualquier dataset en formato YOLO, con el
    mismo código de métricas que el notebook 03: `ap_per_class` y `box_iou` de Ultralytics.
  - El CSV se actualiza por modelo, así que DE06 puede sumar su fila sin volver a evaluar los demás.
  - El test público se evaluó una vez, con los tres modelos terminados.
- **Decisiones y por qué:**
  - **Se evalúa en CPU por defecto.** Es donde corre la app, y en CPU el resultado no cambia de una corrida a otra.
  - **Faster R-CNN se mide con `DetectorFasterRCNN`, la misma clase que usa la app.** Así el número del paper es
    el del detector que se entrega.
  - **El YOLOv9 base se evalúa con las cajas que devuelve, que vienen en píxeles enteros.** Ese redondeo lo
    perjudica un poco en el mAP50-95, pero es su salida real.
- **Problemas encontrados:**
  - **El control contra el notebook 03 falló al principio:** el script daba 0,012 menos de mAP50-95.
    - La causa estaba en `DetectorFasterRCNN`, de DE05. En el entrenamiento la imagen se achicaba con OpenCV, y el
      detector dejaba que la achicara torchvision, con otra interpolación.
    - Se corrigió en `deteccion.py`: ahora el detector achica la imagen igual que el entrenamiento. Con eso, el
      mAP50-95 en validación pasó de 0,586 a 0,600.
    - La corrección mejora también la app, y no cambia la interfaz `detect`.
  - **Con este script se cerró el control que DE05 había dejado pendiente.** Con los pesos de YOLO26 en esta
    máquina, la medición propia y `YOLO.val` dan lo mismo: diferencia de +0,007 en mAP50-95.
- **Resultados** (con el comando que los generó):
  - **Control en validación** (`.venv/bin/python herramientas/evaluar_detectores.py --split val`,
    `resultados/evaluacion_publico_val.csv`). El script menos el notebook dio:
    - YOLO26n: −0,002 de mAP50 y +0,007 de mAP50-95.
    - Faster R-CNN: +0,007 de mAP50 y +0,002 de mAP50-95.
    - El umbral del YOLOv9 base quedó en 0,40, con F1 0,847 en validación (`resultados/yolov9_base_umbrales_val.csv`).
  - **Test público, 134 fotos y 153 patentes**
    (`.venv/bin/python herramientas/evaluar_detectores.py --split test --modelos yolov9_base yolo26n faster_rcnn`,
    `resultados/evaluacion_publico_test.csv`):

    | | mAP50 | mAP50-95 | Umbral | Precisión | Recall | F1 |
    |---|---|---|---|---|---|---|
    | YOLOv9 base | 0,737 | 0,351 | 0,40 | 0,821 | 0,752 | 0,785 |
    | YOLO26n | 0,848 | 0,536 | 0,40 | 0,870 | 0,830 | 0,850 |
    | Faster R-CNN | 0,865 | 0,522 | 0,95 | 0,910 | 0,863 | 0,886 |

    Precisión, recall y F1 son con el umbral de cada modelo.
  - **Lectura de la tabla, según el protocolo:**
    - **El ajuste fino suma mucho:** los dos modelos propios le sacan más de 0,17 de mAP50-95 a la línea base.
    - **YOLO26n y Faster R-CNN quedan empatados en el test.** La diferencia de mAP50-95 es de 0,014, por debajo
      del margen de ruido de 0,031. La ventaja de YOLO26 en validación, de 0,045, no se sostuvo.
    - **Con su umbral, Faster R-CNN encuentra más patentes y se equivoca menos:** 132 aciertos y 13 falsos
      positivos, contra 127 y 19 de YOLO26n.
    - **Los tres dan menos en test que en validación,** algo esperable porque validación se usó para elegir.
- **Pendientes que quedaron:**
  - El test propio, cuando DT07 y DT08 tengan las fotos: `--datos <carpeta> --conjunto propio`.
  - La fila de YOLO26n sin aumento, en DE06.
