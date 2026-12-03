# DE11 · Analizar los errores del detector

- **Estado de la spec:** implementada (con los pesos de la M4; falta la M5)
- **Responsable:** Gonzalo
- **Horas estimadas:** 2

## Objetivo

Mirar los falsos positivos y los falsos negativos del detector en la partición de prueba y agruparlos por
causa (patente lejana, de costado, con reflejo, etiqueta incompleta, etc.). Sirve para la sección de análisis
de errores del paper: explica con casos concretos dónde falla el sistema.

## Depende de

- `DE07`: `herramientas/evaluar_detectores.py` (carga del test y emparejamiento con IoU ≥ 0,5). Se reusa ese
  código para que los errores sean exactamente los que cuenta la tabla.
- `DE04`: YOLO26n con su umbral (`modelos/yolo26n_patentes.json`).
- `DE09` (tabla comparativa) no tiene spec; la tabla ya está en el paper con los números de DE07.

## Entradas

- La partición de prueba: `datos_entrenamiento/dataset_patentes/images/test/` y `labels/test/`.
- `modelos/yolo26n_patentes.pt` y su `.json`.

## Salidas

- `herramientas/analizar_errores.py`.
- `resultados/errores_detector_test.csv`: una fila por error, con la foto, el tipo (falso positivo o falso
  negativo), la caja, la confianza, el mejor IoU con una caja real y el tamaño de la patente en píxeles.
- `resultados/errores_detector_test.png`: grilla con todos los errores (verde la caja real, rojo la predicha).
- `datos/errores/causas_de11.csv`: la causa de cada error, asignada a ojo. En git.
- Una figura para el paper con entre seis y ocho ejemplos, en `paper/figuras/`.

## Criterios de aceptación

- [x] La cantidad de falsos positivos y falsos negativos del CSV coincide con la que da `evaluar_detectores.py`
      para los mismos pesos y el mismo umbral: 13 y 27 en los dos.
- [x] Cada error tiene una causa en `causas_de11.csv`.
- [x] Entre seis y ocho ejemplos con su causa, en la figura del paper (seis del detector y dos del OCR).

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python herramientas/analizar_errores.py
```

- Comparar los totales que imprime con los de `evaluar_detectores.py --split test --modelos yolo26n` corrido
  con los mismos pesos.
- Revisar la grilla.

## Fuera de alcance

- Faster R-CNN y la línea base: se analiza el detector que usa el sistema.
- Corregir etiquetas o volver a entrenar: si aparecen etiquetas mal hechas, se anotan y nada más.
- Los errores del OCR ya están en `resultados/evaluacion_ocr_detalle.csv` (OC05).

## Bitácora

- **Qué se hizo:**
  - `herramientas/analizar_errores.py` importa la carga y el emparejamiento de `evaluar_detectores.py`, así
    los errores son los mismos que cuenta la tabla. Para cada falso negativo anota también la predicción más
    cercana aunque esté bajo el umbral: dice si falló el modelo o el umbral.
  - Revisión a ojo de los 40 errores en `resultados/errores_detector_test.png` y causa de cada uno en
    `datos/errores/causas_de11.csv`.
  - La misma corrida arma la figura del paper (`paper/figuras/errores.png`).
- **Decisiones y por qué:**
  - **Se usaron los pesos de YOLO26n de la M4** (umbral 0,55), porque los de la M5 (los de la tabla del paper,
    umbral 0,40) están en la máquina de Martín. Los tipos de error no deberían cambiar, porque es la misma red
    con los mismos datos, pero los conteos sí. Por eso queda pendiente repetirlo con los pesos de la M5.
  - Para comprobar los conteos se evaluó este modelo en test con `evaluar_detectores.py --conjunto control_m4`
    (archivo aparte, `resultados/evaluacion_control_m4_test.csv`, para no pisar la tabla de DE07). No se eligió
    nada mirando ese número: el modelo de la M4 no compite, solo sirve de control.
- **Problemas encontrados:**
  - **Casi la mitad de los errores son de las etiquetas, no del modelo:** 19 de 40. En `xenon__00045` una sola
    caja real cubre una pila de cinco patentes, y el modelo marca cada una (5 falsos positivos y 1 falso
    negativo). En varias fotos la caja real cubre todo el paragolpes o el auto entero. Y hay 3 patentes reales
    sin etiquetar, que el modelo encuentra y cuentan como falsos positivos. No se corrigieron: está fuera de
    alcance y cambiaría el test.
  - Una de las patentes sin detectar es de una moto (`xenon__00323`), que quedaron fuera del alcance.
- **Resultados** (con el comando que los generó):
  - `.venv/bin/python herramientas/analizar_errores.py`, pesos de la M4, umbral 0,55: 13 falsos positivos y
    27 falsos negativos en las 134 fotos de prueba (153 patentes). Control: `evaluar_detectores.py --split test
    --modelos yolo26n --conjunto control_m4` da P 0,906 y R 0,824, es decir, los mismos 13 y 27.

    | Causa | Falsos negativos | Falsos positivos | Total |
    |---|---|---|---|
    | Etiqueta mal hecha | 7 | 9 | 16 |
    | Patente sin etiquetar | — | 3 | 3 |
    | Patente lejana (menos de 65 px de ancho) | 9 | — | 9 |
    | Confianza bajo el umbral | 4 | — | 4 |
    | Patente tapada o de costado | 4 | — | 4 |
    | Patente oscura o borrosa | 2 | — | 2 |
    | Caja del modelo mal ajustada | — | 1 | 1 |
    | Moto | 1 | — | 1 |

  - **Lectura:** de los 21 errores que sí son del modelo, la causa principal es la distancia: patentes de
    menos de 65 píxeles de ancho, varias de 10 a 25 píxeles en fotos de 3000 o 4000. En la barrera el auto se
    acerca, así que es el caso que menos preocupa. Le siguen las patentes que el modelo encuentra pero con
    confianza baja, las tapadas o muy de costado y las oscuras.
- **Pendientes que quedaron:**
  - **Repetir con los pesos de la M5** (los de la tabla del paper). Lo corre Martín con el mismo comando; si
    cambian los errores, hay que revisar las causas nuevas en `causas_de11.csv`.
