# OC05 · Evaluar los motores de OCR

- **Estado de la spec:** implementada (con las 85 patentes de la etapa 1 de DT10)
- **Responsable:** Gonzalo
- **Horas estimadas:** 3

## Objetivo

Medir qué tan bien lee cada motor de OCR una patente ya recortada, y cuánto aporta la corrección por
formato argentino. Es la tabla de OCR del paper.

Se comparan:

| Motor | Sin corrección por formato | Con corrección por formato |
|---|---|---|
| EasyOCR (genérico) | ✓ | ✓ |
| fast-plate-ocr, modelo global | ✓ | ✓ |

Solo autos. El preprocesado de OC01 queda afuera porque esa tarea no está hecha.

## Depende de

- `DT10`: `prototipo/datos/ocr/recortes.csv` y los recortes.
- `OC02` y `OC03`: `OcrEasy` y `OcrFastPlate` en `prototipo/ocr.py`.
- `OC04`: `limpiar` y `normalizar` en `prototipo/postproceso.py`.
- Ya no depende de `OC01`.

## Entradas

- `prototipo/datos/ocr/recortes.csv` (filas con `estado` distinto de `ilegible`).
- `prototipo/datos_entrenamiento/recortes_ocr/`.

## Salidas

- `prototipo/herramientas/evaluar_ocr.py`.
- `prototipo/resultados/evaluacion_ocr.csv`: una fila por motor y variante, con la cantidad de patentes,
  el porcentaje de patentes leídas completas sin error, el CER, el porcentaje de lecturas no confiables y la
  latencia por recorte (media, mediana y percentil 95).
- `prototipo/resultados/evaluacion_ocr_detalle.csv`: una fila por recorte y motor, con el texto real, el
  texto crudo, el texto corregido y si acertó. Sirve para el análisis de errores.
- Tests de la distancia de edición en `prototipo/tests/`.

## Cómo se mide

- **Sin corrección:** el texto crudo pasa solo por `limpiar` (mayúsculas, solo letras y números, sin
  "REPÚBLICA ARGENTINA" ni "MERCOSUR").
- **Con corrección:** el texto crudo pasa por `normalizar`, que lo encaja en un formato y corrige caracteres
  parecidos.
- **Patente correcta:** el texto que queda es igual al real, carácter por carácter.
- **No confiable:** con corrección, cuando `normalizar` no encuentra formato. Se cuenta como error en
  "patente correcta", pero también se informa aparte, porque en el sistema no es lo mismo: una lectura
  equivocada puede dejar pasar a quien no debe, una no confiable solo pide que el auto se acerque.
- **CER:** distancia de edición (Levenshtein) entre el texto leído y el real, dividida por el largo del real,
  promediada sobre las patentes. Si la lectura es no confiable, se usa el texto limpio.
- **Latencia:** milisegundos por recorte en CPU, con 10 recortes de calentamiento. Se anota el equipo.
- **No se ajusta nada mirando estos números.** La corrección por formato ya está fija
  (`MAX_CORRECCIONES = 2`). Si se quisiera cambiar, se decide con la parte de obs9r que no es test y se
  vuelve a medir.

## Criterios de aceptación

- [x] `evaluacion_ocr.csv` con las cuatro filas de la tabla de arriba, para todas las patentes de DT10.
- [x] Además, las mismas cuatro filas solo con las patentes del test público, para poder citarlas aparte.
- [x] Los tests de la distancia de edición pasan.
- [x] Revisión a mano de 10 filas al azar del detalle: el texto real, el leído y el acierto coinciden.
- [x] Tabla lista para el paper, con el equipo y el motor anotados: Apple M5, CPU.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q
.venv/bin/python herramientas/evaluar_ocr.py
```

## Fuera de alcance

- Motos.
- Preprocesado de los recortes (OC01).
- Leer sobre las cajas del detector en vez de las reales: eso es el sistema completo (PI06).
- Comparar con el modelo `argentinian-plates-cnn-model` de fast-plate-ocr. Es una idea para después: se
  suma como una fila más si hay tiempo.

## Bitácora

- **Qué se hizo:**
  - `metricas_ocr.py` (distancia de edición y CER) con 6 tests en `tests/test_metricas_ocr.py`.
  - `herramientas/evaluar_ocr.py`: cada motor lee cada recorte una vez y con esa lectura se calculan las dos
    variantes. Además de lo pedido, cuenta las lecturas **con formato válido pero equivocadas**, que son las
    peligrosas: el sistema las daría por buenas.
- **Decisiones y por qué:**
  - Se evaluó con las 85 patentes de la etapa 1 de DT10 (obs9r). Solo 13 son del test público, así que la
    fila "test público" sirve de control y no para sacar conclusiones.
- **Problemas encontrados:**
  - **Dos etiquetas de obs9r traían un espacio** (`UFA 770`, `GOL 428`) y contaban como error aunque el OCR
    leyera bien. Se corrigió en `armar_recortes_ocr.py` (DT10): el texto real queda solo con letras y números.
  - **Un proceso del sistema (el servidor de Bluetooth de macOS) ocupaba un núcleo de la CPU** durante la
    medición de latencia en la M5, y también durante las anteriores en esa máquina (DE08). No se puede frenar sin
    reiniciar. Las mediciones de la M5 son comparables entre sí (ver PI12).
  - **La corrección por formato todavía tiene las plantillas de moto.** Con EasyOCR, varias lecturas malas de
    autos se "arreglan" hasta encajar en un formato de moto (`IQ097II`, `HB521OW`). Con las motos fuera del
    alcance, conviene sacar esas plantillas de `postproceso.py` y volver a medir (queda como pendiente, toca
    OC04).
- **Resultados** (con el comando que los generó):
  - `.venv/bin/python herramientas/evaluar_ocr.py`, en la Mac con Apple M5, CPU, enchufada y sin modo de bajo
    consumo. Tablas en `resultados/evaluacion_ocr.csv` y `evaluacion_ocr_detalle.csv`.
  - La exactitud no depende de la máquina: una corrida anterior en una M4 dio las mismas 170 lecturas. Solo
    cambia la latencia.
  - **Las 85 patentes:**

    | Motor | Corrección | Correctas | CER | No confiables | Con formato pero mal | ms (media / p95) |
    |---|---|---|---|---|---|---|
    | EasyOCR | no | 6 (7,1 %) | 0,513 | — | — | 76,8 / 338,0 |
    | EasyOCR | sí | 8 (9,4 %) | 0,505 | 62,4 % | 24 | 76,8 / 338,0 |
    | fast-plate-ocr | no | 80 (94,1 %) | 0,010 | — | — | 7,3 / 8,8 |
    | fast-plate-ocr | sí | 80 (94,1 %) | 0,010 | 1,2 % | 4 | 7,3 / 8,8 |

  - **Test público (13 patentes):** EasyOCR 0 correctas; fast-plate-ocr 12 (92,3 %).
  - **Lectura:**
    - fast-plate-ocr lee bien 94 de cada 100 patentes y es 10 veces más rápido que EasyOCR.
    - EasyOCR no sirve para este problema: muchas veces lee el marco o "ARGENTINA" en vez de la patente, o
      pierde caracteres, y su tiempo es muy irregular (p95 de 338 ms).
    - **La corrección por formato no le suma nada a fast-plate-ocr.** Sus 5 errores son confusiones entre
      letras parecidas (W/M, G/C, N/M), un 0 leído como 8 en una posición de dígito y un carácter de más. La
      corrección solo cambia letras por dígitos y al revés, así que no puede arreglarlos. El de más sí lo
      detecta: pasa a no confiable en lugar de dar una patente equivocada.
    - A EasyOCR la corrección le suma 2 aciertos, pero también convierte lecturas malas en patentes con
      formato válido (24 de 85).
- **Resultados con las 178 patentes (2026-12-06):** con la etapa 2 de DT10 se sumaron 93 transcriptas del
  test. `.venv/bin/python herramientas/evaluar_ocr.py`, en la M4 de Gonzalo (solo para la exactitud, que no
  depende de la máquina).

    | Motor | Corrección | Correctas | CER | No confiables | Con formato pero mal |
    |---|---|---|---|---|---|
    | EasyOCR | no | 19 (10,7 %) | 0,456 | — | — |
    | EasyOCR | sí | 21 (11,8 %) | 0,453 | 61,8 % | 47 |
    | fast-plate-ocr | no | 169 (94,9 %) | 0,021 | — | — |
    | fast-plate-ocr | sí | 169 (94,9 %) | 0,021 | 2,2 % | 5 |

  - Solo la partición de prueba (106 patentes): fast-plate-ocr 101 (95,3 %). La preocupación de que obs9r
    fuera más fácil no se confirmó: en el test da lo mismo.
  - Los 9 errores de fast-plate-ocr: 5 confusiones con formato válido (W/M, G/C, N/M, D/O y 0/8) y 4 lecturas
    con caracteres de más o de menos, que la corrección pasa a no confiables.
  - **La latencia del paper sigue siendo la de la M5** (corrida de Martín, commit `c123535`, 85 recortes): la
    latencia por recorte no depende de cuántos haya. El CSV actual tiene la latencia de la M4 de esta corrida;
    si se quiere el CSV entero de la M5, Martín vuelve a correr el mismo comando.
- **Pendientes que quedaron:**
  - Sacar las plantillas de moto de `postproceso.py` (OC04) y volver a correr.
  - Idea: probar `argentinian-plates-cnn-model` de fast-plate-ocr como una fila más.
