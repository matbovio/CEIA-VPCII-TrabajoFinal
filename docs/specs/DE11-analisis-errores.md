# DE11 · Analizar los errores del detector

- **Estado de la spec:** implementada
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
      para los mismos pesos y el mismo umbral: 19 y 26 en los dos.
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
  - Revisión a ojo de los 45 errores en `resultados/errores_detector_test.png` y causa de cada uno en
    `datos/errores/causas_de11.csv`. Las causas se emparejan con los errores por foto, tipo y caja
    (IoU ≥ 0,5), así que sirven aunque se corra con otros pesos.
  - La misma corrida arma la figura del paper (`paper/figuras/errores.png`).
- **Decisiones y por qué:**
  - **Se usaron los pesos de YOLO26n de la tabla del paper** (Mac M5, umbral 0,40), los mismos de DE07.
  - **Si el modelo marca la patente con una caja ajustada y la caja real es floja, el falso positivo y el falso
    negativo cuentan como etiqueta mal hecha,** aunque la patente sea chica u oscura: el modelo la encontró.
  - **La causa sale de lo que se ve en la foto.** "Confianza bajo el umbral" queda para patentes claras que el
    modelo encuentra cerca del umbral. Con estos pesos no hay ninguna. De las cuatro que salían así en una
    primera corrida con pesos entrenados en una M4, dos ya no son error y las otras dos salen con menos de 0,03:
    van por su causa visible (sucia y en sombra; 48 px).
  - **Una causa nueva, "fondo confundido con patente",** para un falso positivo sobre el borde de un cordón de
    cemento (`xenon__00224`). No encaja en ninguna de las otras, y ponerlo como moto (la foto es de una moto)
    lo sacaría de los errores del modelo.
  - **En la figura, el ejemplo de patente lejana es `xenon__00628`:** cuatro patentes de 11 a 27 px en una
    foto de 3024 px. El ejemplo anterior pasó a etiqueta mal hecha.
- **Problemas encontrados:**
  - **Más de la mitad de los errores son de las etiquetas, no del modelo:** 24 de 45. En `xenon__00045` una
    sola caja real cubre una pila de cinco patentes, y el modelo marca cada una (5 falsos positivos y 1 falso
    negativo). En varias fotos la caja real cubre todo el paragolpes o el auto entero, o es más grande que la
    patente. Y hay 4 patentes reales sin etiquetar, que el modelo encuentra y cuentan como falsos positivos. No
    se corrigieron: está fuera de alcance y cambiaría el test.
  - **El test tiene motos, aunque SE01 dice que el split no tiene ninguna.** Hay al menos seis fotos de motos
    (`xenon__00128`, `00164`, `00224`, `00251`, `00271` y `00323`). Cinco errores son de la patente de una moto.
  - **`xenon__00081` y `xenon__00229` son la misma foto,** una recortada, y las dos están en el test: sus
    errores cuentan dos veces.
- **Resultados** (con el comando que los generó):
  - `.venv/bin/python herramientas/analizar_errores.py`, en la Mac M5, pesos `yolo26n_patentes.pt`, umbral
    0,40: 19 falsos positivos y 26 falsos negativos en las 134 fotos de prueba (153 patentes). Son los mismos
    que la fila `yolo26n` de `resultados/evaluacion_publico_test.csv` (DE07).

    | Causa | Falsos negativos | Falsos positivos | Total |
    |---|---|---|---|
    | Etiqueta mal hecha | 9 | 11 | 20 |
    | Patente sin etiquetar | — | 4 | 4 |
    | Patente lejana (menos de 65 px de ancho) | 8 | — | 8 |
    | Patente tapada o de costado | 4 | — | 4 |
    | Patente oscura o borrosa | 2 | — | 2 |
    | Caja del modelo mal ajustada | — | 1 | 1 |
    | Fondo confundido con patente | — | 1 | 1 |
    | Moto (fuera del alcance) | 3 | 2 | 5 |
    | **Total** | **26** | **19** | **45** |

  - **Lectura:** de los 16 errores que sí son del modelo, la causa principal es la distancia: 8 patentes de
    menos de 65 píxeles de ancho, varias de 11 a 27 píxeles en fotos de 2560 o 3024. En la barrera el auto se
    acerca, así que es el caso que menos preocupa. Le siguen las patentes tapadas o muy de costado y las
    oscuras. Solo un falso positivo es una confusión con el fondo.
- **Pendientes que quedaron:**
  - Pasar los conteos, la causa nueva y la figura al paper (sección III-D).
  - Corregir en SE01 el dato de que el split no tiene motos, o aclararlo en el paper.
