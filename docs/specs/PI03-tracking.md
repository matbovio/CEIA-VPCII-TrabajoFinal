# PI03 · Agregar tracking en video

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 2

## Objetivo

ByteTrack de Ultralytics para que cada patente mantenga un mismo identificador entre cuadros.

## Depende de

- `PI02`: el contrato `detect(frame) -> list[Deteccion]` (`prototipo/contratos.py`) y los detectores de
  `prototipo/deteccion.py`.

## Entradas

- La lista de `Deteccion` que devuelve cualquier detector en cada cuadro. El tracking no sabe qué detector se usa.

## Salidas

- `prototipo/seguimiento.py`: la clase `Seguidor`.
  - Recibe las detecciones de un cuadro y devuelve cada una con el ID de su vehículo.
  - La caja que devuelve es la del detector, no la que predice el tracker.
  - Une los huecos del detector con la regla de un vehículo por escena (ver la bitácora). Se puede apagar.
- `prototipo/tests/test_seguimiento.py`.
- `prototipo/requirements.txt`: se suma `lap`, que ByteTrack necesita para asociar cajas.

## Criterios de aceptación

- [x] Una patente que se mueve de a poco entre cuadros conserva el mismo ID, y una que aparece en otro lado recibe
      uno nuevo (test).
- [x] Cada vehículo conserva su ID a lo largo de un video de prueba, también procesando uno de cada tres cuadros,
      como pasa en la app cuando la CPU no llega.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q tests/test_seguimiento.py
.venv/bin/python herramientas/procesar_video.py <video propio> --cada 3   # la herramienta es de PI05
```

## Fuera de alcance

- Varios vehículos en la misma escena (Alcance). El tracking los separa, pero no se evalúa.
- Elegir otro tracker o ajustar ByteTrack con datos propios.

## Bitácora

- **Qué se hizo:**
  - `Seguidor` usa el `BYTETracker` de Ultralytics sobre las detecciones de cualquier detector.
  - Las detecciones se le pasan en el formato que espera, así que funciona igual con YOLO26, Faster R-CNN y el YOLOv9
    base.
- **Decisiones y por qué:**
  - **ByteTrack no vuelve a filtrar por confianza.** Las detecciones ya pasaron el umbral del detector, que se eligió
    con validación.
  - **Asocia por superposición, desde un 10 % de IoU, sin mezclar la confianza.** La patente es chica, y cuando la
    CPU no llega la app saltea cuadros, así que entre dos cuadros procesados se superpone poco.
  - **Regla de un vehículo por escena.** Si ByteTrack da un ID nuevo poco después de que se dejó de ver otro vehículo
    (45 cuadros como máximo), es el mismo vehículo. Se apoya en el supuesto del Alcance: un solo vehículo por escena.
    Se apaga con `un_vehiculo_por_escena=False`. Está en `docs/decisiones.md`.
- **Problemas encontrados:**
  - **ByteTrack solo cambiaba el ID del auto a mitad del video.** Cuando el auto dobla lejos de la cámara, el detector
    pierde la patente entre los cuadros 177 y 205, con solo dos detecciones sueltas. Después la patente reaparece en
    otro lugar del cuadro.
    - Ningún ajuste de ByteTrack lo arregló. Se probaron esperas de 30, 45 y 60 cuadros y superposiciones mínimas de
      1 % y 5 %, procesando todos los cuadros y uno de cada 2, 3 y 4.
    - El efecto era un mismo auto registrado dos veces: una "no confiable", de cuando estaba lejos, y una con la
      decisión.
    - La regla de un vehículo por escena lo resuelve.
  - **`lap` faltaba.** Ultralytics lo instaló solo en el `.venv` la primera vez que se importó el tracker (versión
    0.5.14), así que se agregó a `requirements.txt` para que no dependa de eso.
- **Resultados** (con el comando que los generó):
  - Video propio de 10,6 s, de un auto que se acerca a la cámara. Es material de terceros y no se sube al repo.
  - Comando: `.venv/bin/python herramientas/procesar_video.py <video> --cada N`, y lo mismo con
    `--sin-regla-un-vehiculo`.
  - IDs en el orden en que aparecen:

    | Cuadros procesados | Solo ByteTrack | Con la regla |
    |---|---|---|
    | Todos | 1, 4 | 1 |
    | Uno de cada 2 | 1, 2, 3 | 1 |
    | Uno de cada 3 | 1, 3, 6 | 1 |
    | Uno de cada 4 | 1, 9 | 1 |

  - Con la regla, el auto queda con un solo ID y una sola decisión en los cuatro casos.
  - `.venv/bin/pytest -q tests/test_seguimiento.py`: 7 tests, pasan.
- **Pendientes que quedaron:**
  - Probar con más videos propios, cuando estén (DT08). Hoy hay uno solo.
  - Con varios vehículos en la escena, la regla se tiene que apagar. Está fuera del Alcance.
