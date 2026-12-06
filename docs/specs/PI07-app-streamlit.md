# PI07 · App de Streamlit: subir un video y verlo procesado

- **Estado de la spec:** implementada (falta que el grupo apruebe el cambio de Alcance, ver `docs/decisiones.md`)
- **Responsable:** Martin
- **Horas estimadas:** 4

> El título es el del tablero. La app se hizo con un servidor propio y una página web en vez de Streamlit, y simula
> una playa con varias cámaras. Ver `docs/decisiones.md`.

## Objetivo

Una app que simula la garita de una playa de estacionamiento y deja ver cómo trabaja el modelo.

- **Las cámaras son videos grabados.** Cada cámara reproduce un video de la carpeta `prototipo/videos/` en loop, como
  si fuera en vivo.
- **Cada cuadro pasa por el pipeline de video:** detección, seguimiento, votación y estado.
- **La barrera se abre sola** si la patente está entre los vehículos autorizados.
- **Cada cámara se puede inspeccionar:**
  - zoom y pausa, avance cuadro a cuadro e ir a cualquier punto del video;
  - cambiar el detector, el umbral y el OCR en vivo, y ver cómo cambia la confianza;
  - comparar los tres detectores en cada cuadro, en vivo.
- **La configuración general queda aparte, en el Laboratorio,** junto con la prueba con fotos de la app anterior.

## Depende de

- `PI04` y `PI09`: `Votacion` y `LectorVehiculos`, que deciden una vez por vehículo.
- `PI03`: `Seguidor`.
- `PI02`: los detectores (`deteccion.py`), los OCR (`ocr.py`) y `pipeline.recortar`.
- `PI05`: `catalogo.py`, que arma cada detector y cada OCR. Los colores de los estados son los de `overlay.py`.
- `PI01`: `Validador` (`validacion.py`), sin cambios.

## Entradas

- `prototipo/videos/`: la carpeta de videos.
  - Los videos se suben desde la app ("Agregar cámara") o se copian a mano.
  - Está fuera de git, salvo `LEEME.md`: los videos tienen patentes de terceros.
- `prototipo/datos/autorizadas.csv`: las patentes de ejemplo con las que arranca la lista la primera vez.
- Los pesos de `prototipo/modelos/`, como en la app anterior.

## Salidas

- `prototipo/playa/`, la app:
  - `__main__.py`: `.venv/bin/python -m playa` levanta el servidor en `http://127.0.0.1:8000`.
  - `servidor.py`: las rutas, el login y el WebSocket. El WebSocket manda cada cuadro junto con su telemetría: las
    cajas, lo que leyó el OCR y el estado del vehículo.
  - `camaras.py`: una cámara por video.
    - Un hilo reproduce el video a la velocidad elegida y procesa el cuadro que corresponde a la hora.
    - Atiende las órdenes de pausa, paso, ir a un cuadro y velocidad.
    - Guarda la traza de confianza de cada detector que se usó.
  - `motor.py`: los modelos, cargados una vez y compartidos, cada uno con su candado. El umbral de cada cámara se
    aplica después de detectar.
  - `almacen.py`: la carpeta de videos, las cámaras, los autorizados, los ajustes y los eventos.
  - `web/`: la página (`index.html`, `estilos.css`, `base.js`, `sala.js`, `otras.js`). No usa librerías externas.
- `prototipo/videos/LEEME.md`.
- `prototipo/datos_locales/`, fuera de git:
  - `camaras.json`: cada cámara con su video, su nombre, si es entrada o salida, y su detector, umbral y OCR.
  - `registrados.csv`: los vehículos autorizados y sus titulares.
  - `autorizadas.csv`: las patentes activas, que es lo que lee el `Validador`.
  - `ajustes.json`: el modelo de las cámaras nuevas y los parámetros de la lectura en video.
- En `prototipo/salidas/`, fuera de git:
  - `registro.csv`: el del `Validador`, una fila por decisión.
  - `eventos.csv`: cada cambio de estado, con la cámara y el titular.
- `prototipo/estados.py`: se suma `LectorVehiculos.descartar()`. Al saltar a otro punto del video, olvida a los
  vehículos sin registrarlos.
- `prototipo/tests/test_playa.py` y un test más en `tests/test_estados.py`.
- `prototipo/.gitignore`, `prototipo/requirements.txt` y `prototipo/README.md`.

## Criterios de aceptación

- [x] `.venv/bin/python -m playa` abre la app. Sin iniciar sesión, la API responde 401; con `admin` / `admin`, entra.
- [x] Cada cámara reproduce su video en loop a velocidad real, y todas se ven a la vez.
- [x] Un video propio se procesa en pantalla de punta a punta. Cada vehículo pasa por los estados de PI09 y termina
      en una decisión. Con "Permitido", la barrera de esa cámara se abre.
- [x] "Agregar cámara" elige un video de `prototipo/videos/` o sube uno nuevo a esa carpeta. Quitar una cámara no
      borra su video. Un video que no usa ninguna cámara se puede borrar desde la app.
- [x] En cada cámara se puede:
  - hacer zoom con la rueda, arrastrar y seguir la patente;
  - pausar, avanzar o retroceder un cuadro, ir a cualquier cuadro y cambiar la velocidad (¼×, ½×, 1× y 2×).
- [x] **Cada cámara elige su detector, su umbral y su OCR, y el cambio se ve enseguida:**
  - en pausa, sobre el mismo cuadro;
  - en la línea de tiempo, como una traza por detector.
- [x] **Lo que el detector ve por debajo del umbral se dibuja como descartado.**
- [x] "Comparar modelos" corre los tres detectores en cada cuadro, cada uno con su umbral de validación, en vivo o
      en pausa. Muestra sus cajas sobre el video y su confianza y su tiempo al costado.
- [x] El inspector es una sola pantalla, sin scroll, con el zoom del navegador entre 100 % y 175 %: ni la página ni el
      panel de la derecha scrollean. La columna de autorizados nunca queda fuera de la pantalla.
- [x] La configuración general y la prueba con fotos están aparte, en el Laboratorio. La prueba con fotos no escribe
      en el registro de la playa.
- [x] Todos los tests pasan.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q
.venv/bin/python -m playa      # abrir http://127.0.0.1:8000, entrar con admin / admin y agregar una cámara
```

## Fuera de alcance

- Cámara en vivo, varios usuarios y roles, y seguridad real: el login es de demo.
- Descargar el video procesado desde la app. Lo hace la herramienta de PI05.
- El control físico de la barrera.
- Publicar la app: escucha solo en `127.0.0.1`.
- Borrar `app.py`, la app de Streamlit con fotos. Lo decide el grupo.

## Bitácora

- **Qué se hizo:** la app "Garita", en `prototipo/playa/`: un servidor con Starlette y una página web que simulan la
  garita de una playa de estacionamiento. Cada cámara reproduce en loop un video de `prototipo/videos/` y lo pasa por
  el pipeline de video (detección, seguimiento, votación y estado). Si la patente está autorizada, se abre la barrera.
  - **Sala:** las cámaras con sus cajas y la traza de confianza del detector; al costado, lo que pasó hoy (PI10) y
    los autorizados (PI11).
  - **Inspector de cada cámara:** zoom, pausa, cuadro a cuadro, la línea de tiempo con la traza de cada detector, el
    detector, el umbral y el OCR de la cámara, el recorte que recibe el OCR, los votos y la comparación de los tres
    detectores.
  - **Registro** (PI10) y **Laboratorio:** el modelo de las cámaras nuevas, los parámetros de la lectura en video y la
    prueba con fotos.
- **Decisiones y por qué** (las que afectan a otras tareas están en `docs/decisiones.md`):
  - **Un servidor propio en vez de Streamlit.** Streamlit vuelve a correr todo el script en cada interacción y no está
    pensado para varios videos en vivo. Starlette, uvicorn y websockets ya venían con Streamlit.
  - **Un solo WebSocket por navegador lleva los cuadros de todas las cámaras, cada uno con su telemetría,** y las
    cajas las dibuja el navegador. Así coinciden siempre con el cuadro y se ven nítidas con zoom.
  - **Los detectores corren desde una confianza de 0,10 y el umbral de cada cámara se aplica después.** Se ve lo que
    el modelo descarta y el umbral cambia en vivo. El seguimiento y la votación usan solo lo que pasa el umbral.
  - **Cada modelo se carga una vez y tiene su candado,** compartido por las cámaras que lo usan.
  - **Saltar a otro punto del video reinicia el seguimiento sin registrar nada** (`LectorVehiculos.descartar`). Si
    no, el salto contaría como un vehículo que se fue sin lectura.
  - **La comparación corre los tres detectores en cada cuadro, pero la decisión usa el de la cámara.** Mientras
    compara, la cámara procesa menos cuadros por segundo, por Faster R-CNN.
  - **La carpeta de videos está aparte de las cámaras:** un video puede alimentar varias cámaras, y quitar una cámara
    no lo borra.
  - **El login es de demo:** sesiones en memoria, cookie `HttpOnly` y el servidor escucha solo en `127.0.0.1`.
  - **La prueba con fotos escribe en su propio registro** (`salidas/registro_pruebas.csv`).
- **Problemas encontrados:**
  - Durante un hueco del detector, la cámara mostraba "Esperando un vehículo". Ahora muestra el estado del vehículo
    que sigue en escena.
  - El navegador usaba copias guardadas de los archivos de la página después de cambiarlos. Ahora cada archivo va con
    su versión en la dirección y el navegador lo revalida. Hay un test.
- **Resultados** (con el comando que los generó):
  - `.venv/bin/pytest -q`: 62 tests, pasan. Son los 25 de antes más 37 nuevos, de PI03, PI04, PI09 y la app.
  - `.venv/bin/python -m playa`, con un video propio, YOLO26n y fast-plate-ocr en la CPU de una Mac M5: la app muestra
    entre 20 y 30 cuadros por segundo por cámara. No es una medición: los FPS se miden en PI06.
  - Un cuadro con la comparación prendida, según la app:

    | Detector | Confianza | Tiempo |
    |---|---|---|
    | YOLO26n | 0,58 | 21 ms |
    | Faster R-CNN | 0,99 | 171 ms |
    | YOLOv9 base | 0,76 | 6 ms |

  - Recorrido con Chrome (playwright, scripts fuera del repo), sin errores en la consola:
    - pausa, cuadro a cuadro, ir a un cuadro, zoom y seguir la patente;
    - subir el umbral convierte en descartada una caja de menor confianza;
    - cambiar de detector y de OCR, y comparar los tres sin pausar;
    - agregar y quitar una cámara, y subir y borrar un video de la carpeta;
    - el Registro y el Laboratorio;
    - el inspector entra en la ventana, sin scroll, con el zoom del navegador al 100, 125, 150 y 175 %.
- **Pendientes que quedaron:**
  - Que el grupo apruebe el cambio de Alcance y, si lo aprueba, actualizar la sección Alcance del README.
  - Decidir si se borra `app.py`.
  - Descargar el video procesado desde la app. Hoy lo hace `herramientas/procesar_video.py` (PI05).
  - Medir los FPS de la app con varias cámaras y con cada detector (PI06).
