# Prototipo (mock-up) del pipeline

Prueba de la arquitectura de punta a punta: detectar la patente → recortarla → leerla con OCR → validarla
contra la lista de autorizados. Con fotos, y con video: seguimiento, votación entre cuadros y estados. No
reemplaza las tareas del tablero: sirve para probar las interfaces (SE06) y tener números tempranos antes de
hacerlo bien en `src/`.

Las decisiones que salieron de acá están en [`../docs/decisiones.md`](../docs/decisiones.md).

## Qué hay

| Archivo | Qué hace |
|---|---|
| `contratos.py` | Qué entra y qué sale de cada etapa: `detect`, `read_plate`, `validate` (propuesta para SE06) |
| `deteccion.py` | Detectores: nuestro YOLO26, nuestro Faster R-CNN, el YOLOv9 pre-entrenado de terceros (línea base) y "foto ya recortada" |
| `ocr.py` | Dos motores de OCR detrás del mismo contrato: EasyOCR y fast-plate-ocr |
| `postproceso.py` | Encaja la lectura en los 4 formatos argentinos y corrige confusiones (0/O, 8/B…) según la posición |
| `validacion.py` | Lista de autorizados (`datos/autorizadas.csv`) y registro de cada decisión |
| `pipeline.py` | Une las etapas; recibe las funciones como parámetros, así se cambia de modelo sin tocarlo |
| `seguimiento.py` | Video: le da un ID a cada vehículo entre cuadros, con ByteTrack (PI03) |
| `votacion.py` | Video: junta las lecturas de un vehículo y decide con la más votada (PI04) |
| `estados.py` | Video: estado de cada vehículo: leyendo, "Acérquese a la cámara", "Detenga el vehículo", permitido, denegado o no confiable (PI09) |
| `overlay.py` | Video: dibuja la caja, la patente con sus votos y el cartel del estado (PI05) |
| `catalogo.py` | Arma cada detector y cada OCR a partir de una clave corta; lo usan la app y las herramientas |
| `playa/` | **App "Garita"**: la playa de estacionamiento en tiempo real, con varias cámaras, un inspector por cámara para ver cómo trabaja el modelo, y login (PI07, PI10 y PI11) |
| `videos/` | La carpeta de videos de las cámaras. Fuera de git, salvo su `LEEME.md` |
| `app.py` | App de Streamlit anterior: subir fotos y ver cada etapa. La nueva app la incluye en el Laboratorio |
| `notebooks/01_dataset.ipynb` | Arma el dataset desde Roboflow: solo patentes argentinas, sin copias, split 70/15/15 sin fugas |
| `notebooks/02_yolo26.ipynb` | Entrena YOLO26 y elige época y umbral **con validación** (marcado con 🔎) |
| `notebooks/03_faster_rcnn.ipynb` | Entrena Faster R-CNN con el mismo dataset y el mismo criterio que el 02; mide el mAP con las funciones de Ultralytics |
| `herramientas/evaluar_detectores.py` | Evalúa cualquier detector sobre validación o test con el mismo código; es lo único que abre el test (DE07) |
| `herramientas/medir_latencia.py` | Latencia de los detectores con el mismo motor y el mismo hardware |
| `herramientas/procesar_video.py` | Pasa un video entero por el pipeline de video y deja el video dibujado en `salidas/` (PI05) |
| `resultados/` | Métricas generadas por los notebooks y scripts. El test solo aparece en `evaluacion_publico_test.csv` |
| `tests/` | 62 tests: postproceso, validación, seguimiento, votación, estados y la app |

## Cómo correrlo

```bash
cd prototipo
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m ipykernel install --user --name prototipo-patentes --display-name "Python 3.11 (prototipo patentes)"
```

- **Tests:** `.venv/bin/pytest -q`
- **App de la playa (Garita):** `.venv/bin/python -m playa` y abrir `http://127.0.0.1:8000`, con usuario `admin` y
  clave `admin`.
  - **Cámaras:** "Agregar cámara" elige un video de `videos/` o sube uno nuevo a esa carpeta (también se pueden
    copiar a mano). Cada cámara reproduce su video en loop, como si fuera en vivo.
  - **Inspector:** con un clic en una cámara se abre su inspector. Entra en una sola pantalla: si la ventana es baja,
    el panel de la derecha pasa a dos pestañas.
    - Zoom con la rueda o siguiendo la patente.
    - Pausa con la barra espaciadora, cuadro a cuadro con las flechas, ir a un cuadro con un clic en la línea de
      tiempo, y velocidad de ¼× a 2×.
    - Detector, umbral y OCR propios de la cámara. El detector se elige con un clic en su fila, y el umbral también
      se arrastra sobre la traza.
    - "Comparar modelos" (tecla C): los tres detectores en cada cuadro, en vivo o en pausa.
  - **Autorizados:** se cargan y se editan al costado de las cámaras. Si la patente leída está en la lista, la
    barrera se abre sola.
  - **Laboratorio:** el modelo de las cámaras nuevas, los parámetros de la lectura en video y la prueba con fotos
    de la app anterior.
  - **Modelos:** sin pesos propios usa el YOLOv9 de terceros. El YOLO26 aparece cuando existe
    `modelos/yolo26n_patentes.pt` (lo genera el notebook 02), y el Faster R-CNN cuando existe
    `modelos/faster_rcnn_patentes.pt` (lo genera el notebook 03).
- **Video procesado, sin la app:** `.venv/bin/python herramientas/procesar_video.py <video>` deja el video dibujado
  en `salidas/` e imprime los estados de cada vehículo.
- **App de fotos anterior:** `.venv/bin/streamlit run app.py` y abrir `http://127.0.0.1:8501`.
- **Dataset:** `notebooks/01_dataset.ipynb`. Necesita la API key de Roboflow en la variable de entorno
  `ROBOFLOW_API_KEY` (o en los secretos de Colab). Deja todo en `datos_entrenamiento/`.
- **Entrenar YOLO26:** `notebooks/02_yolo26.ipynb` con `ETAPA = "completo"` (34 minutos en una Mac M5).
  Para dejarlo corriendo aunque se cierre la terminal, ver `herramientas/correr_notebook.py`.
- **Entrenar Faster R-CNN:** `notebooks/03_faster_rcnn.ipynb` con `ETAPA = "completo"` (15 épocas, unos
  57 minutos en una Mac M5). Con `ETAPA = "humo"` corre 3 épocas en unos 10 minutos.

`datos_entrenamiento/`, `modelos/`, `corridas/`, `salidas/`, `datos_locales/` y los videos de `videos/` están fuera
de git: tienen fotos, videos, nombres y patentes de terceros, y los pesos se publican aparte.

## Resultados hasta ahora

| | |
|---|---|
| Dataset | 887 fotos argentinas (xenon v1, 8aydr v1, obs9r v2): 620 train / 133 val / 134 test |
| YOLO26n (validación) | mAP50 0,90 · mAP50-95 0,64 · precisión 0,95 · recall 0,88 con umbral 0,40 (época 44 de 64, Mac M5) |
| Faster R-CNN (validación) | mAP50 0,90 · mAP50-95 0,60 · precisión 0,95 · recall 0,85 con umbral 0,95 (época 8 de 15) |
| Test público (DE07) | mAP50-95: YOLOv9 base 0,35 · YOLO26n 0,54 · Faster R-CNN 0,52. F1 con su umbral: 0,79 · 0,85 · 0,89 |
| Latencia en Mac M5 (DE08) | PyTorch en CPU, como la app: YOLO26n 22 ms · Faster R-CNN 253 ms. ONNX en CPU: YOLOv9 base 34 · YOLO26n 21 · Faster R-CNN 299 ms. Chip de IA: 7,2 · 9,2 ms · Faster R-CNN no corre |

## Pendiente

- Que el grupo apruebe el cambio de Alcance de la app: varias cámaras simuladas, login y página propia en vez de
  Streamlit (ver `docs/decisiones.md`). Y decidir si se borra `app.py`.
- Elegir con videos propios los parámetros de la lectura en video y medir los FPS de la app (PI06).
- Evaluar con fotos y videos propios (DT07, DT08), con `herramientas/evaluar_detectores.py --datos`.
- Confirmar con el grupo el contrato de `validate`: recibe la `Lectura` entera, no solo el texto, para
  poder registrar la confianza.
