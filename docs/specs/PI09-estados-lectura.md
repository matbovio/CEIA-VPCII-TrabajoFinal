# PI09 · Estados de la lectura y mensajes

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 2

## Objetivo

Máquina de estados por vehículo: leyendo, reposicionarse (la lectura no es confiable después de N cuadros o la patente se ve muy chica), permitido o denegado. La lectura sin formato argentino cuenta como no confiable.

## Depende de

- `PI04`: la `Votacion` de cada vehículo (`prototipo/votacion.py`).
- `PI01`: `validate`, que decide y deja cada decisión en el registro (`prototipo/validacion.py`).

## Entradas

- Cada cuadro, con los vehículos que devuelve el `Seguidor` de PI03.
- `read_plate` y `validate`, que se reciben como parámetros, igual que en `pipeline.py`.

## Salidas

- `prototipo/estados.py`: la clase `LectorVehiculos`, una por cámara. En cada cuadro actualiza el estado de cada
  vehículo:
  - **Leyendo:** hay patente y se juntan votos.
  - **Reposicionarse, con el mensaje "Acérquese a la cámara":** la patente mide menos que el ancho mínimo. No se corre
    el OCR, porque a ese tamaño lee mal.
  - **Reposicionarse, con el mensaje "Detenga el vehículo":** pasaron los cuadros máximos leyendo y la votación
    todavía no decidió.
  - **Permitido o Denegado:** la votación decidió y `validate` comparó la ganadora con la lista. Es el estado final.
  - **No confiable:** el vehículo se fue sin que la votación decidiera. También es final, y nunca es un "Denegado"
    (Alcance).
- Cada cambio de estado se avisa a una función que recibe la clase. La app lo usa para el registro de eventos.
- `LectorVehiculos.descartar()`: olvida a los vehículos sin registrarlos. La app lo usa cuando se salta a otro cuadro
  del video (PI07).
- `prototipo/tests/test_estados.py`.

## Criterios de aceptación

- [x] Cada vehículo de un video de prueba termina en un estado final, y los cambios de estado quedan en el registro.
- [x] La patente chica pasa a "Acérquese a la cámara" sin correr el OCR. La lectura que no se decide en N cuadros
      pasa a "Detenga el vehículo". El vehículo que se va sin decisión termina como no confiable. Un vehículo
      que aparece en menos de 5 cuadros se descarta como ruido del detector (tests).
- [x] Cada vehículo pasa una sola vez por `validate`, así que deja una sola fila en `salidas/registro.csv`.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q tests/test_estados.py
.venv/bin/python herramientas/procesar_video.py <video propio>   # la herramienta es de PI05
```

## Fuera de alcance

- Dibujar los estados sobre el video (PI05) y mostrarlos en la app (PI07 y PI10).
- Elegir los parámetros con datos (PI06).

## Bitácora

- **Qué se hizo:**
  - `LectorVehiculos` lleva el estado de cada vehículo de una cámara y avisa cada cambio.
  - Recibe `read_plate` y `validate` como parámetros, así que sirve con cualquier OCR y con el `Validador` de PI01
    sin tocarlo.
- **Decisiones y por qué:**
  - **Ancho mínimo de 40 px.** En el video de prueba, el OCR empezó a leer bien la patente recién cuando medía unos
    36 px; más chica, leía basura. Por debajo del mínimo no se corre el OCR, lo que además ahorra CPU.
  - **"Detenga el vehículo" a los 30 cuadros con OCR sin decidir.** En los cuadros sin OCR la patente está chica, y
    ahí corresponde "Acérquese".
  - **El vehículo que se va sin decisión pasa por `validate` con una lectura sin formato.** Así queda "no confiable"
    en el registro, como pide el Alcance, y nunca como "Denegado".
  - **Los cambios de estado se avisan desde que el vehículo se confirma, a los 5 cuadros.** Antes puede ser ruido
    del detector, y ese ruido se descarta sin registrar nada.
  - **El registro de los cambios de estado lo escribe quien usa la clase.** La app lo deja en
    `salidas/eventos.csv` y `herramientas/procesar_video.py` lo imprime. El `registro.csv` del `Validador` sigue
    teniendo una fila por decisión.
- **Problemas encontrados:**
  - Por un cambio de ID del seguimiento, el mismo auto quedaba dos veces en el registro. Se resolvió en PI03.
- **Resultados** (con el comando que los generó):
  - Comando: `.venv/bin/python herramientas/procesar_video.py <video>`.
    - El auto pasa por "Acérquese a la cámara" mientras está lejos, después por "Leyendo" y termina en "Denegado".
    - Con la lista de ejemplo, la patente del video no está.
    - Pasa una sola vez por `validate`.
  - En la app, con la patente agregada a la lista, la misma secuencia termina en "Permitido"
    (`salidas/eventos.csv`; ver PI11).
  - `.venv/bin/pytest -q tests/test_estados.py`: 8 tests, pasan.
- **Pendientes que quedaron:**
  - Elegir el ancho mínimo y los cuadros máximos con los videos propios (PI06).
