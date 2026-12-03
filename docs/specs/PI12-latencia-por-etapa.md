# PI12 · Medir la latencia por etapa sobre imagen

- **Estado de la spec:** implementada (medida en la M4; falta la M5)
- **Responsable:** Gonzalo
- **Horas estimadas:** 2

## Objetivo

Saber cuánto tarda el sistema completo en procesar una patente, desde que entra la imagen hasta que se
decide si está autorizada, y cuánto aporta cada etapa. Se mide sobre fotos, sin video, así que no depende de
los videos propios. Es la tabla de latencia del paper (sección III-C) y dice si el sistema puede seguir el
ritmo de un video de 30 cuadros por segundo.

## Depende de

- `PI02` Pipeline sobre una imagen: `recortar()` y `procesar_imagen()` en `prototipo/pipeline.py`.
- `DE04` y `DE08`: YOLO26n con su umbral (`prototipo/modelos/yolo26n_patentes.json`) y cómo se mide la
  latencia del detector (calentamiento, pasadas, motor).
- `OC05`: fast-plate-ocr es el OCR que lee mejor y más rápido.
- `PI01`: `Validador` en `prototipo/validacion.py`.
- `DE12` y `OC06` (elegir el detector y el OCR finales) no tienen spec todavía. Acá se usan YOLO26n y
  fast-plate-ocr porque es lo que dicen DE07, DE08 y OC05; si esas tareas eligen otra cosa, se vuelve a correr.

## Entradas

- Las 133 fotos de validación (`prototipo/datos_entrenamiento/dataset_patentes/images/val/`), las mismas que
  usa DE08. La latencia no depende de la partición.
- `prototipo/modelos/yolo26n_patentes.pt` y su `.json`.
- `prototipo/datos/autorizadas.csv`.

## Salidas

- `prototipo/herramientas/medir_latencia_etapas.py`.
- `prototipo/resultados/latencia_etapas.csv`: una fila por etapa, con media, mediana, percentil 95 y cuántas
  veces se midió, más dos filas de total (por patente y por imagen) y los FPS por imagen. Se anota el equipo.

## Cómo se mide

- **Motor:** el mismo que usa la app. YOLO26n con PyTorch en CPU y fast-plate-ocr en CPU.
- **Etapas, cada una con su cronómetro:**
  1. Detección: `detect(imagen)`.
  2. Recorte: `recortar()` de cada caja.
  3. OCR: el modelo de fast-plate-ocr sobre el recorte, sin la corrección.
  4. Corrección por formato: `normalizar()` sobre el texto crudo.
  5. Validación: `Validador` contra la lista, con el registro escrito en una carpeta temporal para no tocar el
     de la app.
- **Total por patente:** detección de la imagen + recorte + OCR + corrección + validación de esa patente. En
  una imagen con dos patentes, la detección se cuenta una vez por imagen.
- **Total por imagen y FPS:** lo que tarda una imagen completa, con todas sus patentes. Los FPS son
  1000 / ms por imagen, y se comparan con los 30 de un video.
- **Repeticiones:** 10 imágenes de calentamiento y 3 pasadas por las 133 fotos, igual que DE08.
- **Hardware:** el protocolo (DE02) pide medir todo en la Mac M5. Si se corre en otra máquina, el CSV lo
  anota y en el paper va aclarado, o se vuelve a correr en la M5 con el mismo comando.

## Criterios de aceptación

- [x] `latencia_etapas.csv` con las cinco etapas, los dos totales y los FPS.
- [x] La suma de las medias de las etapas da el total por patente (con una diferencia menor al 5 %, por el
      tiempo que no está dentro de ningún cronómetro). Las etapas suman el 100,0 % del total por imagen.
- [ ] La detección de YOLO26n en PyTorch CPU da un número parecido al de DE08 en la misma máquina. No se
      cumple del todo: 26,5 ms contra 21,2 ms de la M4 en DE08 (ver problemas).
- [x] El registro de la app (`prototipo/salidas/registro.csv`) no cambia: 8 líneas antes y después.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python herramientas/medir_latencia_etapas.py
```

- Comparar la fila de detección con `resultados/latencia_detectores.csv` (fila "YOLO26n propio, PyTorch,
  CPU") en la misma máquina.
- Revisar que `salidas/registro.csv` tenga la misma cantidad de filas antes y después.

## Fuera de alcance

- Video, tracking y votación: el tiempo hasta la decisión en video es de PI06.
- EasyOCR y Faster R-CNN: ya se descartaron por exactitud y velocidad (OC05, DE08).
- Optimizar alguna etapa.

## Bitácora

- **Qué se hizo:**
  - `herramientas/medir_latencia_etapas.py`: recorre las mismas etapas que `procesar_imagen()`, con un
    cronómetro en cada una. El OCR se llama sin la corrección, para medirla aparte.
  - Además del total, controla cuánto tiempo queda fuera de los cronómetros: las etapas suman el 100,0 %.
- **Decisiones y por qué:**
  - **Se midió en la Mac M4 de Gonzalo**, no en la M5 que pide el protocolo (DE02). Los números del paper
    quedan marcados como de la M4 hasta que se repita en la M5.
  - Los pesos de YOLO26n son los de la M4 (los de la M5 están en la máquina de Martín). Para la latencia da
    igual: es la misma red con el mismo tamaño de entrada; cambian los pesos, no las cuentas.
- **Problemas encontrados:**
  - **La detección dio 26,5 ms, contra 21,2 ms que midió DE08 en esta misma M4 en noviembre** (commit
    `13d7b00`). Dos corridas seguidas dieron casi lo mismo (26,8 y 26,5), así que no es ruido de una corrida.
    Lo más probable: esta vez la Mac estaba a batería, y DE08 pide medir enchufada y sin modo de bajo consumo.
    Por eso conviene que el número del paper salga de la M5, enchufada.
- **Resultados** (con el comando que los generó):
  - `.venv/bin/python herramientas/medir_latencia_etapas.py`, Apple M4, CPU, a batería.
    Tabla en `resultados/latencia_etapas.csv`. 137 patentes detectadas en las 133 fotos, 3 pasadas.

    | Etapa | Media (ms) | p95 (ms) |
    |---|---|---|
    | Detección (YOLO26n, PyTorch) | 26,5 | 32,6 |
    | Recorte | 0,03 | 0,08 |
    | OCR (fast-plate-ocr) | 6,5 | 6,8 |
    | Corrección por formato | 0,01 | 0,01 |
    | Validación | 0,18 | 0,22 |
    | **Total por patente** | **33,0** | **39,3** |
    | Total por imagen | 33,4 | 40,4 |

  - **Lectura:**
    - Una patente tarda unos 33 ms de punta a punta. El 80 % es la detección y el 20 % el OCR. Recorte,
      corrección y validación juntos no llegan a 0,25 ms.
    - Por imagen da unos 30 cuadros por segundo: justo el ritmo de un video de 30 fps. En PI06, con video,
      el OCR se corre solo hasta decidir cada vehículo, así que en la mayoría de los cuadros el costo es solo
      la detección.
- **Pendientes que quedaron:**
  - **Repetir la medición en la Mac M5 de Martín**, enchufada y sin modo de bajo consumo, con el mismo
    comando, y actualizar la tabla del paper (sección III-C).
