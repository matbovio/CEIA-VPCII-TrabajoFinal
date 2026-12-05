# PI12 · Medir la latencia por etapa sobre imagen

- **Estado de la spec:** implementada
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
- [x] La detección de YOLO26n en PyTorch CPU da un número parecido al de DE08 en la misma máquina: 23,6 ms
      contra 22,1 ms en la M5, con las mismas 147 patentes.
- [x] El registro de la app (`prototipo/salidas/registro.csv`) no cambia: 7400 líneas antes y después, con el
      mismo contenido.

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
  - **Se midió en la Mac M5, con los pesos de YOLO26n de la tabla del paper (umbral 0,40),** como pide el
    protocolo (DE02).
- **Problemas encontrados:**
  - **Una primera medición en una M4, a batería, dio 26,5 ms de detección,** contra 21,2 ms de DE08 en esa
    misma máquina. Dos corridas dieron casi lo mismo, así que no era ruido: la latencia cambia si la Mac no
    está enchufada. Por eso se repitió en la M5, enchufada y sin modo de bajo consumo.
  - **Un proceso del sistema (el servidor de Bluetooth de macOS) ocupaba un núcleo de la CPU** durante la
    medición, y también durante las anteriores en la M5, incluida DE08. No se puede frenar sin reiniciar. La
    detección coincide con DE08, así que las mediciones de la M5 son comparables entre sí.
- **Resultados** (con el comando que los generó):
  - `caffeinate -is .venv/bin/python herramientas/medir_latencia_etapas.py`, Apple M5, CPU, enchufada y sin
    modo de bajo consumo. Tabla en `resultados/latencia_etapas.csv`. 147 patentes detectadas en las 133
    fotos, 3 pasadas.

    | Etapa | Media (ms) | p95 (ms) |
    |---|---|---|
    | Detección (YOLO26n, PyTorch) | 23,6 | 28,5 |
    | Recorte | 0,03 | 0,06 |
    | OCR (fast-plate-ocr) | 7,8 | 9,6 |
    | Corrección por formato | 0,01 | 0,02 |
    | Validación | 0,17 | 0,25 |
    | **Total por patente** | **31,3** | **36,9** |
    | Total por imagen | 32,5 | 42,6 |

  - **Lectura:**
    - Una patente tarda unos 31 ms de punta a punta. El 75 % es la detección y el 25 % el OCR. Recorte,
      corrección y validación juntos no llegan a 0,25 ms.
    - Por imagen da 30,8 cuadros por segundo: justo el ritmo de un video de 30 fps. En PI06, con video,
      el OCR se corre solo hasta decidir cada vehículo, así que en la mayoría de los cuadros el costo es solo
      la detección.
- **Pendientes que quedaron:**
  - Pasar estos números al paper: la tabla de latencia (sección III-C), la conclusión 6 y el resumen.
