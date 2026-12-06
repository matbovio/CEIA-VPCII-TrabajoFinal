# PI11 · Editar la lista de autorizados desde la app

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 1

## Objetivo

Agregar y sacar patentes de la lista sin salir de la app, validando el formato al cargarlas.

## Depende de

- `PI07`: la app (`prototipo/playa/`).
- `PI01`: el `Validador`, que lee la lista de un CSV con la columna `patente`.
- `OC04`: `limpiar` y `formato_exacto` (`prototipo/postproceso.py`), para validar el formato.

## Entradas

- Lo que se carga en la lista de autorizados de la Sala: la patente, el titular y una descripción del vehículo, que
  es opcional.

## Salidas

- `prototipo/datos_locales/registrados.csv`: los vehículos autorizados, con las columnas `patente`, `titular`,
  `vehiculo`, `alta` y `activo`.
- `prototipo/datos_locales/autorizadas.csv`: se vuelve a escribir en cada cambio, solo con las patentes activas. Es
  lo que lee el `Validador`, así que `validacion.py` no cambia.
- La lista de autorizados, en la Sala, al lado de las cámaras. Está en `prototipo/playa/web/` y
  `prototipo/playa/servidor.py`, compartidos con PI07 y PI10. Desde ahí, sin cambiar de pantalla, se puede:
  - Agregar un vehículo, con la patente y el titular en una sola línea.
  - Editar el titular y el vehículo.
  - Suspender o reactivar un vehículo sin borrarlo, como un abono vencido.
  - Sacar un vehículo de la lista.
  - Autorizar o reactivar una patente denegada desde "Pasaron hoy".

## Criterios de aceptación

- [x] Todo se edita desde la pantalla principal, sin cambiar de página.
- [x] Una patente sin formato argentino no se puede cargar, y el error lo dice. Lo comprueba un test.
- [x] Una patente agregada en la app pasa de denegada a permitida en la próxima vuelta del video, sin reiniciar.
- [x] Una patente suspendida pasa a denegada.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q tests/test_playa.py
.venv/bin/python -m playa      # agregar la patente del video y esperar la próxima vuelta
```

## Fuera de alcance

- Vencimientos automáticos, horarios y cupos.
- Importar la lista desde otro sistema.

## Bitácora

- **Qué se hizo:**
  - La lista de autorizados vive en la Sala, al lado de las cámaras:
    - Arriba, una línea para agregar una patente con su titular.
    - Cada fila se edita en el lugar: titular y vehículo, suspender o reactivar, y quitar con una confirmación en la
      misma fila.
  - **En "Pasaron hoy", una patente denegada se autoriza ahí mismo:** "Autorizar" pide el titular. Si estaba
    suspendida, el botón es "Reactivar".
  - Mientras se escribe la patente, dice qué formato tiene o qué le falta.
  - El servidor vuelve a validar el formato y no deja cargar una patente repetida.
- **Decisiones y por qué:**
  - **La lista guarda también el titular.** Una playa necesita saber de quién es cada auto, y eso es lo que muestra el
    monitoreo.
  - **El `Validador` (PI01) no cambia:**
    - Lee `datos_locales/autorizadas.csv`, que se vuelve a escribir en cada cambio solo con las patentes activas.
    - Después de cada cambio se arma un `Validador` nuevo, así que vale desde la próxima lectura, sin reiniciar.
  - **Suspender en vez de borrar,** como un abono vencido: el vehículo sigue en la lista, pero se deniega.
  - **La primera vez, la lista arranca con las patentes de ejemplo de `datos/autorizadas.csv`.** Los datos reales
    quedan en `datos_locales/`, fuera de git.
- **Problemas encontrados:** ninguno.
- **Resultados** (con el comando que los generó):
  - `.venv/bin/pytest -q tests/test_playa.py`: 18 tests, pasan. Entre ellos:
    - la patente sin formato no entra;
    - al suspender, la decisión pasa de permitido a denegado;
    - el titular se edita.
  - En la app, con Chrome:
    - `AB12` da el error de formato.
    - Se agregó la patente del video de prueba.
    - En `salidas/eventos.csv`, el auto de la vuelta 13 quedó "Denegado". En la vuelta 14, ya con la patente
      agregada, quedó "Permitido", y se abrieron las barreras de las dos cámaras.
  - **En la Sala, con Chrome:**
    - Se agregó `AC456DE` con su titular.
    - Se editaron el titular y el vehículo, se suspendió y se quitó, todo sin cambiar de pantalla.
    - Se sacó de la lista la patente del video. Cuando apareció denegada en "Pasaron hoy", se la autorizó desde ahí.
- **Pendientes que quedaron:** ninguno.
