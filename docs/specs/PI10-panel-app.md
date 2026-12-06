# PI10 · Panel de lectura y registro en la app

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 2

## Objetivo

Al lado del video: lectura actual, votos, estado, FPS y la tabla de decisiones que se va llenando.

## Depende de

- `PI07`: la app, sus cámaras y el WebSocket (`prototipo/playa/`).

## Entradas

- Lo que publica cada cámara: el estado de sus vehículos y los cambios de estado.
- `prototipo/salidas/eventos.csv`, para la página de registro.

## Salidas

- En `prototipo/playa/web/` y `prototipo/playa/servidor.py`, que son archivos compartidos con PI07 y PI11:
  - **En la Sala, la pantalla principal:**
    - Cada cámara muestra su estado, el mensaje, la patente más votada con sus votos, los FPS de procesamiento y la
      traza de la confianza del detector.
    - En el inspector de una cámara se ven además lo que leyó el OCR en cada cuadro y los votos de cada lectura.
    - Al costado, "Pasaron hoy": los totales del día y las últimas decisiones con el recorte de la patente, el titular
      y la hora.
  - **Registro**, que tiene tres partes:
    - La tabla de decisiones, la más nueva arriba.
    - Filtros por estado, por cámara y por patente.
    - La descarga del CSV.

## Criterios de aceptación

- [x] El panel se actualiza mientras se procesa el video, sin recargar la página.
- [x] Cada decisión aparece en los últimos accesos y en el registro, con la cámara, el titular y los votos.
- [x] Se ven los FPS de procesamiento de cada cámara.

## Cómo verificar

Desde `prototipo/`, con `.venv/bin/python -m playa` y una cámara agregada, mirar la Sala, el inspector de la cámara y
el Registro mientras corre.

## Fuera de alcance

- Gráficos históricos y estadísticas por titular.
- Informar los FPS como resultado del paper. Eso sale de PI06, con un script.

## Bitácora

- **Qué se hizo:**
  - **En la Sala:**
    - **Cada cámara** muestra:
      - el video con las cajas y el mensaje para el conductor;
      - la patente con el diseño real de la chapa (Mercosur o vieja) y el titular;
      - el detector y su umbral, el cuadro y los FPS;
      - la barrera, que se abre con "Permitido".
    - **Debajo de cada video, la traza de la confianza del detector a lo largo del video,** con el umbral y una cinta
      con el estado del vehículo en cada cuadro.
    - **En el inspector,** la lupa con el recorte que recibe el OCR, lo que leyó, si votó, y los votos de cada lectura.
    - **"Pasaron hoy":**
      - una frase con los totales del día: permitidos, denegados y sin lectura confiable;
      - las últimas decisiones, con el recorte, el titular, la cámara y la hora.
  - **Registro:** la tabla de decisiones, con filtros por estado, cámara y patente o titular. Opcionalmente incluye
    los cambios de estado, y descarga `eventos.csv`.
- **Decisiones y por qué:**
  - **El servidor empuja todo por el WebSocket.** El estado va cuatro veces por segundo y cada evento apenas pasa,
    así que no hace falta recargar ni preguntar.
  - **`salidas/eventos.csv` guarda cada cambio de estado, con la cámara y el titular.** Es lo que pide PI09 y lo que
    lee el registro. El `registro.csv` del `Validador` no cambia de formato.
  - **Los totales se cuentan sobre el día de hoy** y se recuperan de `eventos.csv` al reiniciar.
- **Problemas encontrados:** el estado durante un hueco del detector (ver PI07).
- **Resultados** (con el comando que los generó):
  - Con `.venv/bin/python -m playa` y dos cámaras, en Chrome:
    - Las decisiones aparecen en "Pasaron hoy" y en el registro con la cámara, el titular, los votos (3/3) y la
      confianza.
    - Los FPS y las trazas de cada cámara se actualizan solos.
- **Pendientes que quedaron:**
  - Con el video en loop, los totales del día crecen en cada vuelta. Es la simulación, no un error.
