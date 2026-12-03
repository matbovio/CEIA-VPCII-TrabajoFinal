# Prototipo (mock-up) del pipeline

Prueba de la arquitectura de punta a punta con **fotos**: detectar la patente → recortarla → leerla con
OCR → validarla contra la lista de autorizados. No reemplaza las tareas del tablero: sirve para probar las
interfaces (SE06) y tener números tempranos antes de hacerlo bien en `src/`.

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
| `app.py` | App de Streamlit: subir fotos y ver cada etapa |
| `notebooks/01_dataset.ipynb` | Arma el dataset desde Roboflow: solo patentes argentinas, sin copias, split 70/15/15 sin fugas |
| `notebooks/02_yolo26.ipynb` | Entrena YOLO26 y elige época y umbral **con validación** (marcado con 🔎) |
| `notebooks/03_faster_rcnn.ipynb` | Entrena Faster R-CNN con el mismo dataset y el mismo criterio que el 02; mide el mAP con las funciones de Ultralytics |
| `herramientas/evaluar_detectores.py` | Evalúa cualquier detector sobre validación o test con el mismo código; es lo único que abre el test (DE07) |
| `herramientas/medir_latencia.py` | Latencia de los detectores con el mismo motor y el mismo hardware |
| `resultados/` | Métricas generadas por los notebooks y scripts. El test solo aparece en `evaluacion_publico_test.csv` |
| `tests/` | 25 tests de postproceso y validación |

## Cómo correrlo

```bash
cd prototipo
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m ipykernel install --user --name prototipo-patentes --display-name "Python 3.11 (prototipo patentes)"
```

- **Tests:** `.venv/bin/pytest -q`
- **App:** `.venv/bin/streamlit run app.py` y abrir `http://127.0.0.1:8501`. Sin pesos propios, usa el YOLOv9
  de terceros; el YOLO26 aparece cuando existe `modelos/yolo26n_patentes.pt` (lo genera el notebook 02) y el
  Faster R-CNN cuando existe `modelos/faster_rcnn_patentes.pt` (lo genera el notebook 03).
- **Dataset:** `notebooks/01_dataset.ipynb`. Necesita la API key de Roboflow en la variable de entorno
  `ROBOFLOW_API_KEY` (o en los secretos de Colab). Deja todo en `datos_entrenamiento/`.
- **Entrenar YOLO26:** `notebooks/02_yolo26.ipynb` con `ETAPA = "completo"` (34 minutos en una Mac M5).
  Para dejarlo corriendo aunque se cierre la terminal, ver `herramientas/correr_notebook.py`.
- **Entrenar Faster R-CNN:** `notebooks/03_faster_rcnn.ipynb` con `ETAPA = "completo"` (15 épocas, unos
  57 minutos en una Mac M5). Con `ETAPA = "humo"` corre 3 épocas en unos 10 minutos.

`datos_entrenamiento/`, `modelos/`, `corridas/` y `salidas/` están fuera de git: tienen fotos y patentes de
terceros, y los pesos se publican aparte.

## Resultados hasta ahora

| | |
|---|---|
| Dataset | 887 fotos argentinas (xenon v1, 8aydr v1, obs9r v2): 620 train / 133 val / 134 test |
| YOLO26n (validación) | mAP50 0,90 · mAP50-95 0,64 · precisión 0,95 · recall 0,88 con umbral 0,40 (época 44 de 64, Mac M5) |
| Faster R-CNN (validación) | mAP50 0,90 · mAP50-95 0,60 · precisión 0,95 · recall 0,85 con umbral 0,95 (época 8 de 15) |
| Test público (DE07) | mAP50-95: YOLOv9 base 0,35 · YOLO26n 0,54 · Faster R-CNN 0,52. F1 con su umbral: 0,79 · 0,85 · 0,89 |
| Latencia en Mac M5 (DE08) | PyTorch en CPU, como la app: YOLO26n 22 ms · Faster R-CNN 253 ms. ONNX en CPU: YOLOv9 base 34 · YOLO26n 21 · Faster R-CNN 299 ms. Chip de IA: 7,2 · 9,2 ms · Faster R-CNN no corre |

## Pendiente

- Pasar de fotos a video: tracking y votación entre cuadros.
- Evaluar con fotos y videos propios (DT07, DT08), con `herramientas/evaluar_detectores.py --datos`.
- Confirmar con el grupo el contrato de `validate`: recibe la `Lectura` entera, no solo el texto, para
  poder registrar la confianza.
