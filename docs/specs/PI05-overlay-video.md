# PI05 · Dibujar la salida sobre el video

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 2

## Objetivo

Recuadro de la patente, texto leído y cartel del estado: leyendo, reposicionarse, permitido o denegado.

## Depende de

- `PI03`: el ID de cada vehículo.
- `PI09`: el estado y el mensaje de cada vehículo (`prototipo/estados.py`).

## Entradas

- Un cuadro BGR y los vehículos que devuelve `LectorVehiculos`.
- Para la herramienta: cualquier video que lea OpenCV.

## Salidas

- `prototipo/overlay.py`: la función `dibujar`. Hace tres cosas:
  - Dibuja el recuadro de cada patente, con el color de su estado.
  - Escribe arriba del recuadro la patente más votada y sus votos.
  - Opcionalmente, agrega un cartel con el mensaje del estado. El cartel usa una fuente del sistema, para que
    se vean los acentos.
- `prototipo/herramientas/procesar_video.py`: procesa un video entero, cuadro por cuadro.
  - Deja el video dibujado en `salidas/`, que está fuera de git.
  - Imprime por vehículo los cuadros, los votos y el estado final, más los FPS.
  - Con `--cada N` procesa uno de cada N cuadros, para simular una CPU que no llega.
  - Con `--sin-regla-un-vehiculo` apaga la regla de PI03, para comparar.
- `prototipo/catalogo.py`: arma los detectores y los OCR a partir de una clave corta (`yolo26`, `fast_plate`...).
  Lo usan esta herramienta y la app (PI07).

## Criterios de aceptación

- [x] Video de salida legible: se ve el recuadro, la patente con sus votos y el cartel en cada momento del video.
- [x] La herramienta funciona con los tres detectores y los dos OCR.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python herramientas/procesar_video.py <video propio>
# mirar salidas/<video>_procesado.mp4
```

## Fuera de alcance

- Difuminar las patentes para el paper. Los videos procesados quedan en `salidas/` y no se suben.
- La app (PI07).

## Bitácora

- **Qué se hizo:**
  - `overlay.dibujar` dibuja en cada patente el recuadro con el color de su estado y, arriba, la patente más votada
    con sus votos ("2/3"). El cartel de arriba muestra el mensaje del vehículo más cercano.
  - `herramientas/procesar_video.py` pasa un video entero por el pipeline de video y deja el resultado en
    `salidas/`.
  - `catalogo.py` junta en un lugar cómo se arma cada detector y cada OCR, para que la app y la herramienta usen lo
    mismo.
- **Decisiones y por qué:**
  - **El texto se escribe con Pillow y una fuente del sistema.** `cv2.putText` no tiene acentos, y el cartel dice
    "Acérquese a la cámara". Si no hay ninguna fuente de la lista, se escribe sin acentos.
  - **Los colores de los estados son los mismos que los de la app** (`playa/web/estilos.css`).
  - **En la app, las cajas las dibuja el navegador** con la telemetría de cada cuadro, así se mantienen nítidas con el
    zoom (PI07). Usa los mismos colores. `overlay.dibujar` queda para la herramienta, que deja el video dibujado.
  - **El registro de la herramienta va a un archivo temporal,** para no mezclarse con el de la app.
- **Problemas encontrados:**
  - **EasyOCR no leyó la patente del video de prueba:** 19 intentos y ninguna lectura con formato argentino, así que
    el auto terminó como "no confiable". Con fast-plate-ocr se lee en 4 o 5 cuadros. Es un dato para comparar los
    OCR (OC05).
- **Resultados** (con el comando que los generó):
  - Comando: `.venv/bin/python herramientas/procesar_video.py <video>`. Se revisaron cuadros sueltos del video dibujado:
    - Lejos, el recuadro naranja dice "? 0/3" y el cartel, "ACÉRQUESE A LA CÁMARA".
    - Al decidir, el recuadro pasa a rojo con la patente y el cartel dice "ACCESO DENEGADO".
  - Comando: `--cada 3` con cada combinación de detector y OCR.

    | Detector + OCR | Resultado |
    |---|---|
    | YOLO26n + fast-plate-ocr | Un solo ID, decide con 3 votos |
    | Faster R-CNN + fast-plate-ocr | Un solo ID, decide con 3 votos |
    | YOLOv9 base + fast-plate-ocr | Un solo ID, decide con 3 votos |
    | YOLO26n + fast-plate-ocr con `argentinian-plates-cnn-model` | Un solo ID, decide con 3 votos |
    | YOLO26n + EasyOCR | No confiable: ninguna lectura con formato |

  - Los FPS que imprime la herramienta no se informan: se midieron con la app corriendo al mismo tiempo en la misma
    máquina. Se miden en PI06.
- **Pendientes que quedaron:**
  - Difuminar las patentes en los videos que se muestren en el paper o en la presentación (Alcance).
  - Ofrecer la descarga del video procesado desde la app (PI07 lo dejó fuera de alcance).
