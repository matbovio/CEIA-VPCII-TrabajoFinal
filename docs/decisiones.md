# Registro de decisiones

Acá van las decisiones que afectan a más de una tarea. Una entrada por decisión, la más nueva arriba.
Sirve para el paper (hay que justificar cada elección) y para la defensa.

Formato:

```
## AAAA-MM-DD · Título corto (tarea CÓDIGO)
- Qué se decidió:
- Qué se descartó:
- Por qué:
```

---

## 2026-12-02 · Motos fuera del alcance (tareas SE01, DT05)
- Qué se decidió: el sistema lee solo patentes de autos. Las motos pasan a trabajo futuro, como
  preveía el punto de corte del README.
- Qué se descartó: buscar o etiquetar imágenes de motos antes de la entrega.
- Por qué: el split de DT05 quedó con 0 imágenes de motos (salida de
  `prototipo/datos_entrenamiento/01_dataset_ejecutado.ipynb`), lejos de las unas 100 que pedía el
  punto de corte. Ninguno de los tres datasets argentinos las incluye.

## 2026-12-02 · Alcance ampliado: noche con iluminación y video "en vivo" (tarea SE01)
- Qué se decidió: el sistema también funciona de noche, con una luz que ilumine la patente. El video
  grabado se procesa al ritmo en que se reproduce, como si viniera de una cámara en vivo. Sigue
  quedando afuera tener varios vehículos a la vez en la escena. Reemplaza en esos dos puntos a la
  decisión del 2026-11-17 (video grabado en Streamlit) y al alcance original del README.
- Qué se descartó: limitarse a escenas de día y procesar el video sin respetar su ritmo. Conectar una
  cámara real sigue afuera.
- Por qué: con una luz sobre la patente, la escena de noche se puede leer, y una barrera real funciona
  a toda hora. Mostrar el video como si fuera en vivo deja ver cómo se comportaría el sistema en la
  entrada, sin los problemas de conectar una cámara. A cambio, los FPS de la laptop pasan a importar:
  se comparan con los del video. El entrenamiento es casi todo de día, así que hacen falta videos de
  noche para medir cuánto rinde.

## 2026-11-18 · Datasets del detector: solo los tres argentinos (tareas DT02, DT03, DT05)
- Qué se decidió: el dataset se arma con xenon (v1), 8aydr (v1) y obs9r (v2) de Roboflow Universe:
  887 fotos distintas, 620 de train, 133 de val y 134 de test, con semilla 42. Validación y prueba son
  siempre solo con patentes argentinas. Dos datasets chilenos (benja y miproyecto) quedan preparados
  para sumarse solo a train, como experimento aparte.
- Qué se descartó: benja y miproyecto en val/test (son de Chile), ProductReID (patentes ilegibles de
  cámaras de tránsito), electro-3 (mezcla de países y mosaico) y gallinas (preprocesado de forma que
  ninguna imagen queda como la foto original).
- Por qué: el país de cada dataset se verificó recortando y leyendo sus patentes; el título no alcanza.
  De cada foto se deja una sola copia (mismo nombre original de Roboflow o hash perceptual de 256 bits
  a 15 o menos), para que no haya fugas entre train y test. Comando: `notebooks/01_dataset.ipynb`.

## 2026-11-18 · Detectores: YOLO26 y Faster R-CNN, con YOLOv9 de línea base (tareas DE01, DE04, DE05)
- Qué se decidió: se ajustan con patentes argentinas dos arquitecturas partiendo de pesos de COCO:
  YOLO26 (una etapa, Ultralytics) y Faster R-CNN (dos etapas, torchvision). Como línea base se usa
  un YOLOv9 ya entrenado con patentes por terceros (open-image-models), sin ajustarlo.
- Qué se descartó: YOLO11 (YOLO26 es su sucesor, con la misma API), RT-DETR y RF-DETR (transformers,
  más pesados en CPU) y entrenar un solo detector.
- Por qué: una etapa contra dos es el contraste que se vio en la Clase 4 y es fácil de defender.
  YOLO26 es más rápido en CPU que YOLO11 según Ultralytics (38,9 ms contra 56,1 ms en la versión
  nano) y trae STAL, una asignación de etiquetas pensada para objetos chicos como una patente a
  distancia. Esas cifras son del fabricante: la latencia se mide en DE08. La línea base permite
  mostrar con números cuánto aporta el ajuste fino, que es el eje que pide la consigna.

## 2026-11-18 · Motores de OCR: EasyOCR y fast-plate-ocr (tareas OC02, OC03)
- Qué se decidió: el motor A es EasyOCR y el motor B es fast-plate-ocr. Los dos van detrás de la
  misma interfaz `read_plate` y se comparan en OC05.
- Qué se descartó: PaddleOCR (instalación pesada en Mac), Tesseract (rinde mal en fotos de
  patentes), TrOCR/PARSeq ajustados con recortes propios (no da el tiempo y el OCR es lo
  complementario) y modelos de visión y lenguaje (muy lentos en la laptop).
- Por qué: se compara un OCR genérico contra uno específico de patentes, que tiene modelos
  entrenados con placas argentinas. Los dos corren en CPU, que es donde corre la app.

## 2026-11-17 · Solo patentes argentinas, motos incluidas (tarea SE01)
- Qué se decidió: el sistema lee y valida solo los formatos argentinos: autos y motos, viejo y
  Mercosur. Las motos se evalúan aparte. Una lectura que no encaja en ningún formato argentino se
  trata como no confiable.
- Qué se descartó: aceptar patentes Mercosur de otros países (Brasil, Uruguay, Paraguay).
- Por qué: el material propio se graba acá, así que los formatos extranjeros no se podrían evaluar.
  Con un solo país, el postproceso puede corregir confusiones de caracteres según la posición sin
  ambigüedad. Los datasets extranjeros igual sirven para entrenar el detector, porque la placa es la
  misma. Las motos pasan a trabajo futuro si no se juntan unas 100 imágenes antes del split.

## 2026-11-17 · Video grabado en una app de Streamlit (tarea SE01)
- Qué se decidió: la entrada es un video grabado que se sube a una app de Streamlit y se procesa
  en pantalla mientras se reproduce. Hay un solo vehículo por escena, coincidencia exacta con la
  lista de autorizados y un mensaje de reposicionamiento cuando la lectura no es confiable.
- Qué se descartó: procesar solo imágenes, procesar en tiempo real desde una cámara en vivo y
  usar un script de línea de comandos como demo.
- Por qué: con video tienen sentido el tracking y la votación, y la demo tiene que ser un video
  igual. La cámara en vivo agrega problemas de latencia que no suman al objetivo de la materia.
  La coincidencia exacta evita dejar pasar patentes parecidas. Se entrena en Colab y la app corre
  en una laptop, así que el OCR se corre solo sobre vehículos que todavía no tienen decisión.

## 2026-11-16 · Tema y enfoque del trabajo
- Qué se decidió: control de acceso vehicular con detección de patentes como eje central y OCR como
  complementario, más tracking con votación entre cuadros para la lectura en video.
- Qué se descartó: detección de baches con estimación de profundidad y detección de caídas con pose.
- Por qué: es la opción con menos riesgo de no llegar, se puede grabar material propio fácil y las
  métricas son claras (mAP para el detector, patente completa correcta y error por carácter para el OCR).
