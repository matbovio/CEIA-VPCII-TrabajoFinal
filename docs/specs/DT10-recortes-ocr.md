# DT10 · Armar el set de recortes para evaluar el OCR

- **Estado de la spec:** implementada (etapa 1)
- **Responsable:** Gonzalo
- **Horas estimadas:** 3

## Objetivo

Un conjunto de recortes de patentes, cada uno con el texto real que dice, para medir los motores de OCR
(OC05). Se arma en dos etapas:

1. **obs9r completo.** Es el único dataset que trae el texto: cada etiqueta se llama como la patente.
   Se usan sus 86 fotos (train, val y test), con unas 88 patentes.
2. **Test público transcripto a mano.** Las patentes de xenon y 8aydr del test (unas 140), para llegar
   a unas 200 en total.

Usar obs9r entero no es una fuga: el OCR no se entrena con estos datos, y los recortes salen de las cajas
reales, no del detector.

## Depende de

- `DT05` Fijar el split: `prototipo/datos/split/manifiesto.csv`, con la foto original de Roboflow de cada
  imagen (columna `origen`), que es lo que permite recuperar el texto de obs9r.
- `PI02` Pipeline sobre una imagen: `recortar()` en `prototipo/pipeline.py`, para recortar igual que la app
  (margen del 5 %).
- Ya no depende de `DT08` ni `DT09` (set propio): sin videos todavía, quedan para una etapa 3.

## Entradas

- `prototipo/datos/split/manifiesto.csv`.
- `prototipo/datos_entrenamiento/dataset_patentes/images/` y `labels/`: las fotos y cajas del split.
- `prototipo/datos_entrenamiento/crudos/obs9r/{train,valid,test}/labels/` y `data.yaml`: el texto de cada
  patente de obs9r, que es el nombre de su clase.
- Etapa 2: la planilla de transcripción completada a mano.

## Salidas

- `prototipo/herramientas/armar_recortes_ocr.py`: arma los recortes y el CSV.
- `prototipo/datos_entrenamiento/recortes_ocr/`: un `.png` por patente. Fuera de git, como el resto de las
  fotos.
- `prototipo/datos/ocr/recortes.csv`: una fila por patente, en git. Columnas: `recorte`, `archivo`,
  `fuente`, `split`, `caja`, `texto`, `formato`, `origen_texto` (`obs9r` o `transcripto`), `estado`
  (`ok`, `corregido`, `ilegible` o `excluida`) y `nota`. Solo las `ok` y `corregido` entran en OC05.
- `prototipo/datos/ocr/revision_obs9r.csv`: las correcciones de la revisión a ojo, en git. El script las
  aplica sobre las etiquetas originales.
- `prototipo/resultados/dt10_grilla_obs9r.png`: grilla con cada recorte y su texto, para la revisión a ojo.
- Etapa 2: `prototipo/datos/ocr/transcribir_test.csv`, la planilla para completar a mano.

## Criterios de aceptación

- [x] Etapa 1: todas las patentes de obs9r que quedaron en el split tienen su recorte y su fila en el CSV.
- [x] Etapa 1: cada texto se revisó contra su recorte en la grilla. Las etiquetas sospechosas se corrigieron
      o se marcaron (ver abajo) y la decisión quedó en la columna `nota`.
- [x] Etapa 1: cuando una foto tiene más de una patente, cada caja queda con su propio texto.
- [ ] Etapa 2: al menos 200 patentes en total con `estado` distinto de `ilegible`. No se cumple: quedan 178,
      porque 47 de las 140 del test son ilegibles o están fuera del alcance.

**Etiquetas sospechosas de obs9r que hay que mirar sí o sí:**

- `AB123CD` (5 veces) y `AA000AA`: parecen textos de ejemplo, no patentes reales.
- `AD851`: le faltan caracteres.
- `654HXO`, `870EPB` y `A077BEH`: tienen formato de moto. El split dice que no hay motos, así que puede ser
  una moto mal contada o un texto mal cargado.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python herramientas/armar_recortes_ocr.py
```

- Que imprima cuántas patentes de obs9r hay en el split y que coincida con la suma de `n_patentes` de obs9r
  en el manifiesto.
- Abrir `resultados/dt10_grilla_obs9r.png` y comparar cada recorte con su texto.
- Contar filas por `estado` en `datos/ocr/recortes.csv`.

## Fuera de alcance

- Motos: quedaron fuera del alcance (decisión del 2026-12-02).
- El set propio de videos (DT08 y DT09).
- Preprocesar los recortes: es OC01. Acá se recorta igual que la app y nada más.

## Bitácora

- **Qué se hizo (etapa 1):**
  - `herramientas/armar_recortes_ocr.py` recupera el texto de cada patente de obs9r desde su etiqueta
    original (columna `origen` del manifiesto), caja por caja, y recorta con `recortar()` del pipeline.
  - Comprueba que cada caja del split coincida con la original (tolerancia de 1e-5, porque el split guardó
    6 decimales). Si no coincide, corta con error: así un texto no puede quedar pegado a la caja equivocada.
  - Revisión a ojo de las 88 patentes en `resultados/dt10_grilla_obs9r.png`.
- **Decisiones y por qué:**
  - **Se excluyen 3 patentes** (`datos/ocr/revision_obs9r.csv`): dos son de moto (`A077BEH`, Mercosur en dos
    renglones, y `870EPB`, formato viejo), que quedaron fuera del alcance, y en `obs9r__00036` la caja corta
    la patente y la etiqueta está incompleta (`AD851`).
  - Las etiquetas de ejemplo `AB123CD` y `AA000AA` no llegaron al split: eran copias que DT05 ya había sacado.
  - Ninguna etiqueta hubo que corregir: las 85 restantes coinciden con lo que se ve en el recorte.
- **Problemas encontrados:**
  - **El split sí tiene 2 motos** (las de arriba), aunque el notebook 01 contó 0. El conteo de motos del
    notebook se basa en la clase y no las detectó. No cambia la decisión de dejar las motos fuera: 2 está
    muy lejos de las 100 del punto de corte.
  - **Dos etiquetas traían un espacio** (`UFA 770`, `GOL 428`). Lo encontró OC05: contaban como error aunque
    el OCR leyera bien. Ahora el script deja en el texto real solo letras y números.
- **Resultados** (con el comando que los generó):
  - `.venv/bin/python herramientas/armar_recortes_ocr.py`: 88 patentes de obs9r (coincide con el
    manifiesto), 85 `ok` y 3 `excluida`. Por split: 61 train, 14 val y 13 test.
- **Etapa 2 (preparación):**
  - `armar_recortes_ocr.py` también recorta las 140 patentes del test que no son de obs9r (xenon y 8aydr) y
    arma la planilla `datos/ocr/transcribir_test.csv` y las hojas numeradas en `salidas/transcribir/`
    (fuera de git: tienen las fotos). La planilla no se pisa al volver a correr, así que se completa de a
    partes. Las filas completadas pasan solas a `recortes.csv` con `origen_texto = transcripto`.
  - Estados de la planilla: `ok` (texto completo), `ilegible` y `excluida` (moto o patente extranjera; por
    ejemplo, la #9 es chilena).
- **Etapa 2 (resultados):**
  - Planilla completa: Gonzalo transcribió #1 a #40 y Claude #41 a #140, con la regla "si dudás de un
    carácter, ilegible". Las 5 dudosas de Claude las revisó Gonzalo (corrigió la #56: `GHM737`). La columna
    `nota` dice quién transcribió cada una.
  - De las 140: 93 `ok`, 25 `ilegible` y 22 `excluida` (19 motos, 1 chilena, 1 brasileña y 1 francesa).
  - El set de DT10 queda con **178 patentes**: 85 de obs9r y 93 transcriptas del test.
  - Comando: `.venv/bin/python herramientas/armar_recortes_ocr.py`.
- **Pendientes que quedaron:**
  - Ninguno de DT10. No se llegó a las 200 del criterio (son 178): no quedan más patentes del test para
    sumar sin usar train o val.
