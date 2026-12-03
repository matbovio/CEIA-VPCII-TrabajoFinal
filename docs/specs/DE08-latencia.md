# DE08 · Medir la latencia

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 2

## Objetivo

En la laptop donde corre la app y en la GPU de Colab, con calentamiento previo y promedio de varias corridas.

Concretamente: cuántos milisegundos tarda cada detector por imagen, medidos todos en la misma máquina, con el mismo
método y con los mismos motores. Es la otra mitad de la comparación de DE05: una etapa contra dos en exactitud y
en velocidad.

## Depende de

- `DE04`: los pesos y el umbral de YOLO26n en `prototipo/modelos/yolo26n_patentes.json`, entrenado en la misma
  Mac M5.
- `DE05`: los pesos y el umbral de Faster R-CNN en `prototipo/modelos/faster_rcnn_patentes.json`.
- `DE07`: el umbral del YOLOv9 base, elegido en validación por `evaluar_detectores.py`, en
  `prototipo/resultados/yolov9_base_umbrales_val.csv`.
- `prototipo/herramientas/medir_latencia.py`: el borrador de Gonzalo. Mide YOLOv9 base y YOLO26n en una Mac M4
  y deja `prototipo/resultados/latencia_detectores.csv`.

## Entradas

- Las 133 imágenes de `prototipo/datos_entrenamiento/dataset_patentes/images/val/`. El test no se lee.
- Los pesos y el umbral de cada modelo, desde los `.json` de `prototipo/modelos/`. El YOLOv9 base se baja
  solo (open-image-models). Su umbral es el que eligió DE07 en validación, en `resultados/yolov9_base_umbrales_val.csv`.

## Salidas

- `prototipo/herramientas/medir_latencia.py`, ampliado:
  - Suma Faster R-CNN, medido con la misma clase que usa la app (`DetectorFasterRCNN`).
  - Exporta a ONNX los modelos propios si falta el archivo. Hoy el ONNX de YOLO26 no se genera desde el repo.
  - Lee los pesos y el umbral de cada modelo desde su `.json`, en lugar de tenerlos fijos en el código.
  - Recorre las imágenes 3 veces y anota con qué pesos midió cada modelo.
- `prototipo/resultados/latencia_detectores.csv`: las mismas columnas que la de Gonzalo, más `pesos` y `nota`.
  `nota` explica por qué una combinación no corre. Reemplaza la tabla medida en la M4, que sigue en el historial
  de git y se cita en la bitácora.
- `prototipo/README.md`: la fila de latencia de "Resultados hasta ahora".
- El método queda escrito en `docs/protocolo-evaluacion.md` (DE02), así que no hace falta otra entrada en
  `decisiones.md`.
- `prototipo/modelos/*.onnx`, fuera de git.

## Decisiones

1. **Todo en la misma máquina, la Mac M5.** Comparar un modelo medido en la M4 con otro medido en la M5 mezcla
   el modelo con la máquina. Se vuelven a medir los tres detectores.
2. **Los mismos motores para los dos modelos propios:**
   - PyTorch en CPU: así los corre la app. Es la comparación principal.
   - PyTorch en la GPU de la Mac (MPS).
   - ONNX Runtime en CPU y en el chip de IA (CoreML), los motores que usó Gonzalo. Son los únicos en los que
     corre el YOLOv9 base.

   Faster R-CNN se exporta con `torch.onnx`. Ya se probó: da la misma caja y la misma confianza que PyTorch.
   CoreML no soporta todas sus operaciones. Lo que no soporta corre en la CPU, la misma regla que usó Gonzalo,
   y queda anotado.
3. **Sin Colab.** El objetivo del tablero pide también la GPU de Colab, pero la app corre en la laptop (decisión
   del 2026-11-17), y la GPU de la Mac ya da el número con GPU. Medir en Colab no dice nada del sistema que se
   entrega.
4. **Pesos de YOLO26n: los de DE04, entrenados en la M5.** El ONNX se exporta desde ahí. La columna `pesos`
   dice qué archivo usó cada fila.
5. **El método de Gonzalo, con una corrida más.**
   - Las imágenes ya están en memoria, así que no se mide la lectura del disco.
   - Hay 10 imágenes de calentamiento.
   - Se mide la detección completa: preparar la imagen, correr el modelo y filtrar con el umbral elegido en
     validación.
   - Se informan la media, la mediana, el percentil 95 y los FPS. El objetivo pide "promedio de varias
     corridas", así que se recorren las 133 imágenes 3 veces (399 tiempos por fila).
   - La Mac está enchufada y sin otros programas pesados abiertos.
6. **Cada modelo usa su umbral elegido en validación.** El del YOLOv9 base sale de DE07. Antes estaba fijo en
   0,40, el de la app. El script queda en `herramientas/` y DE09 junta su tabla con la de exactitud.

## Criterios de aceptación

- [x] `latencia_detectores.csv` tiene ms por imagen (media, mediana y p95) y FPS de YOLOv9 base, YOLO26n y
      Faster R-CNN, todos medidos en la misma máquina. La columna `equipo` dice cuál es.
- [x] YOLO26n y Faster R-CNN se miden en los cuatro motores de la decisión 2. Si alguna combinación no corre,
      el motivo queda en la bitácora.
- [x] Control, en cada modelo propio: las cajas de cada motor coinciden con las de PyTorch en CPU (IoU ≥ 0,9)
      en al menos el 98 %. Si una fila no llega, se anota y no se usa para comparar.
- [x] La tabla sale de un solo comando, y el script exporta los ONNX que falten.
- [x] Solo se leen imágenes de validación.
- [x] Los 25 tests siguen pasando.

## Cómo verificar

Desde `prototipo/`:

```bash
# La tabla (con la Mac enchufada y sin otros programas pesados abiertos)
caffeinate -is .venv/bin/python herramientas/medir_latencia.py

# Que no lea el test
grep -n "test" herramientas/medir_latencia.py

# Tests
.venv/bin/pytest -q
```

## Fuera de alcance

- La GPU de Colab (decisión 3).
- El tamaño de cada modelo y la tabla comparativa final (DE09).
- Optimizar los modelos: cuantizar, TensorRT o bajar la resolución.
- La latencia del OCR y del pipeline completo sobre video.

## Bitácora

- **Qué se hizo:**
  - Se amplió el borrador de Gonzalo con Faster R-CNN, en los mismos cuatro motores que YOLO26n.
  - Ahora el script exporta los ONNX que faltan y lee pesos y umbrales de los `.json`.
  - Repite 3 veces la pasada por las imágenes y deja anotados los pesos que usó.
  - Si una combinación no corre, queda en la tabla con el motivo en la columna `nota`.
- **Decisiones y por qué:** las seis de arriba. La 3 (sin Colab) cambia el objetivo del tablero: la app corre en la
  laptop, y la GPU de la Mac ya da el número con GPU.
- **Problemas encontrados:**
  - **Faster R-CNN no corre en CoreML.** CoreML no acepta tensores vacíos, y Faster R-CNN los produce cuando un
    nivel de la pirámide de características se queda sin propuestas en `RoIAlign`. Pasa en algunas fotos y no en
    otras: en una prueba con 5 imágenes había andado.
    - Devolver una lista vacía sería perder patentes, y pasar esas fotos a la CPU mezclaría dos motores en un
      mismo número. Por eso esa fila queda como "no corre".
    - Aun en las fotos donde corre, CoreML acepta 457 de las 1.071 operaciones del modelo, en 37 bloques.
  - **El YOLOv9 base tiene el mismo límite en CoreML,** pero en otro punto: cuando una foto no tiene ninguna
    patente. open-image-models lo maneja y devuelve una lista vacía, que en ese caso es la respuesta correcta
    ([onnxruntime#20372](https://github.com/microsoft/onnxruntime/issues/20372)). Pasó 15 veces en toda la
    corrida, contando el calentamiento. Esas fotos se cronometran con el error incluido.
  - **La exportación de YOLO26 a ONNX no estaba en el repo.** La exportación por defecto de Ultralytics da la
    salida `(1, 5, 8400)` que espera el código de Gonzalo, así que el script la hace solo.
  - **Faster R-CNN tiene que exportarse con el exportador clásico de PyTorch** (`dynamo=False`) y con alto y
    ancho libres.
- **Resultados** (con el comando que los generó):
  - **Comando:** `caffeinate -is .venv/bin/python herramientas/medir_latencia.py`, en una Mac con Apple M5 (4
    núcleos de rendimiento y 6 de eficiencia), enchufada y sin modo de bajo consumo. Tabla en
    `resultados/latencia_detectores.csv`.
  - **Milisegundos por imagen, de media,** sobre 399 tiempos (los FPS entre paréntesis):

    | | PyTorch, CPU (app) | PyTorch, GPU de la Mac | ONNX Runtime, CPU | ONNX Runtime, chip de IA |
    |---|---|---|---|---|
    | YOLOv9 base | No aplica | No aplica | 33,7 (30) | 7,2 (139) |
    | YOLO26n | 22,1 (45) | 9,3 (107) | 20,7 (48) | 9,2 (109) |
    | Faster R-CNN | 253,4 (3,9) | 142,2 (7,0) | 299,1 (3,3) | No corre |

  - **Control:** las cajas de cada motor coinciden con las de PyTorch en CPU en 0,986 para YOLO26n en ONNX, y en
    1,000 para todo lo demás.
  - **Lectura de la tabla:**
    - **En el motor de la app (PyTorch en CPU), Faster R-CNN es 11 veces más lento que YOLO26n,** y 15 veces en la
      GPU de la Mac.
    - **Faster R-CNN no llega a 4 imágenes por segundo en CPU.** Para un video de 30 cuadros por segundo, solo
      podría procesar uno de cada 8 cuadros.
    - **Con la exactitud empatada en el test (DE07), la latencia inclina la elección hacia YOLO26n.**
  - **En la M4 de Gonzalo** (commit `13d7b00`), en ONNX Runtime, YOLO26n tardó 15,8 ms en CPU y 8,4 en el chip de
    IA, y el YOLOv9 base 23,6 y 7,1. Son de otra máquina, así que no se mezclan con esta tabla.
- **Pendientes que quedaron:**
  - Colab, si el grupo lo quiere para el paper (decisión 3).
  - El tamaño de cada modelo y la tabla final (DE09).
  - La latencia del pipeline completo sobre video (PI07), que suma el OCR.
