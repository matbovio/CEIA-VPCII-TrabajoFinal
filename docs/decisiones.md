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
- Corrección (2026-12-06): el conteo del notebook 01 estaba mal, porque mira la clase y no la foto. A ojo
  aparecieron al menos 8 fotos de motos: 2 en obs9r (DT10) y 6 en el test de xenon (DE11). Igual quedan muy
  lejos de 100, así que la decisión no cambia. En el paper se dice que los datasets "casi no las incluyen".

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

## 2026-12-02 · La app simula una playa con varias cámaras, con página propia y login (tareas PI07, PI10 y PI11)
- Qué se decidió:
  - La app pasa a ser "Garita", en `prototipo/playa/`: la garita de una playa de estacionamiento.
  - Cada cámara reproduce en loop un video de la carpeta `prototipo/videos/`, como si fuera en vivo, y lo procesa en
    tiempo real.
  - Cada cámara se puede inspeccionar para mostrar cómo trabaja el modelo: zoom, pausa, cuadro a cuadro, su propio
    detector y umbral, y la comparación de los tres detectores.
  - Tiene login de demo (`admin` / `admin`) y una lista de vehículos autorizados con su titular, editable desde la
    pantalla principal.
  - La configuración general queda aparte, en el Laboratorio, junto con la prueba con fotos de la app anterior.
  - Se hizo con un servidor propio (Starlette y uvicorn) y una página web, sin Streamlit.
- Qué se descartó:
  - **Seguir con Streamlit.** Vuelve a correr todo el script en cada interacción y no está pensado para mostrar
    varios videos en vivo a la vez.
  - **Subir un video, procesarlo entero y ofrecer la descarga dentro de la app.** El video procesado lo deja
    `herramientas/procesar_video.py` (PI05).
- Por qué:
  - La demo muestra el caso de uso completo: una playa que autoriza el acceso sola.
  - Starlette, uvicorn y websockets ya venían con Streamlit, así que no se suman dependencias.
- **Cambia el Alcance acordado en SE01,** que decía "una app de Streamlit" y dejaba afuera "varias cámaras".
  - Lo que no cambia: cada cámara sigue siendo un video grabado con un solo vehículo por escena, y la app corre
    local.
  - Las varias cámaras son varios videos procesados por separado: no hay coordinación entre cámaras.
  - **Falta que el grupo lo apruebe.** Si se aprueba, se actualiza la sección Alcance del README.

## 2026-12-02 · En la app, cada cámara elige su detector y se ve lo que el detector descarta (tarea PI07)
- Qué se decidió:
  - Cada cámara tiene su detector, su umbral y su OCR, que se cambian en vivo.
  - Los detectores corren desde una confianza de 0,10, y el umbral de cada cámara se aplica después.
  - Lo que queda entre 0,10 y el umbral se dibuja como descartado.
  - El seguimiento y la votación usan solo lo que pasa el umbral.
- Qué se descartó: un solo modelo para toda la app, filtrado por el umbral dentro del detector.
- Por qué:
  - La demo tiene que mostrar cómo trabaja el modelo.
  - Ver en el mismo video cómo cambia la confianza con cada detector, y qué deja afuera cada umbral, explica en vivo
    lo que el paper muestra con números (DE07 y DE08).
  - Las métricas del paper no cambian: las sigue calculando `herramientas/evaluar_detectores.py`, con su protocolo
    (DE02).

## 2026-12-02 · Seguimiento: un solo vehículo por escena une los huecos del detector (tarea PI03)
- Qué se decidió: si ByteTrack da un ID nuevo poco después de que se dejó de ver otro vehículo (hasta 45 cuadros),
  se lo toma como el mismo vehículo. Se puede apagar.
- Qué se descartó: ajustar solo ByteTrack. Ninguna combinación de espera y superposición mínima mantuvo el ID en el
  video de prueba.
- Por qué:
  - Cuando el auto dobla lejos de la cámara, el detector pierde la patente casi un segundo, y la patente reaparece en
    otro lugar del cuadro. ByteTrack le daba un ID nuevo.
  - Con eso, el mismo auto quedaba dos veces en el registro: una como "no confiable" y otra con la decisión.
  - Se apoya en el supuesto del Alcance: un solo vehículo por escena. Con la regla, el auto mantiene un ID procesando
    todos los cuadros y uno de cada 2, 3 y 4 (PI03).

## 2026-12-02 · Parámetros iniciales de la lectura en video (tareas PI04 y PI09)
- Qué se decidió:
  - Se decide con 3 lecturas iguales.
  - Vota la lectura con formato argentino y una confianza del OCR de 0,5 o más.
  - Con la patente de menos de 40 px de ancho, se pide "Acérquese a la cámara" y no se corre el OCR.
  - A los 30 cuadros con OCR sin decidir, se pide "Detenga el vehículo".
  - Un vehículo visto en menos de 5 cuadros es ruido del detector.
- Qué se descartó: decidir con una sola lectura, cuadro por cuadro.
- Por qué:
  - En el video de prueba, el OCR empezó a leer bien la patente recién desde unos 36 px de ancho; más chica, leía
    basura.
  - Procesando uno de cada 4 cuadros, una lectura con una letra cambiada quedó afuera por 3 votos contra 1.
  - Son valores de arranque con un solo video: se eligen con datos en PI06, y se pueden cambiar desde la app.

## 2026-11-23 · Se mantiene el aumento de datos en el detector (tarea DE06)
- Qué se decidió: YOLO26n se sigue entrenando con el aumento de datos. Por ahora es el que trae Ultralytics por
  defecto: mosaico, escala, desplazamiento, espejado y color.
- Qué se descartó: entrenar sin aumento.
- Por qué:
  - En validación, sin aumento el mAP50-95 baja de 0,638 a 0,553. Son 0,085, casi tres veces el margen de ruido
    del protocolo.
  - En el test, que no decide, baja de 0,536 a 0,470.
  - El F1 con el umbral elegido queda igual en el test. Lo que se pierde es sobre todo lo bien que la caja ajusta
    a la patente, y de esa caja sale el recorte que lee el OCR.
  - Cuando DT06 defina el aumento propio, se repite la comparación.

## 2026-11-23 · Protocolo de evaluación del detector (tarea DE02)
- Qué se decidió: el protocolo queda escrito en `docs/protocolo-evaluacion.md`.
  - Época, umbral, aumento y variante se eligen con validación.
  - El test se abre solo con el script de DE07, una vez por modelo terminado.
  - La línea base también elige su umbral en validación.
  - Una diferencia de mAP50-95 que no supera la mayor variación entre corridas equivalentes (hoy 0,031) no se
    presenta como mejora.
  - Todos los modelos se entrenan y se miden en la misma máquina, una Mac M5. Por eso YOLO26 se vuelve a
    entrenar en ella (DE03 y DE04).
- Qué se descartó:
  - Repetir cada entrenamiento con varias semillas: no da el tiempo.
  - Mezclar números de la M4 y de la M5.
  - Dejarle a la línea base el umbral de 0,40 que traía la app.
- Por qué: hasta ahora el protocolo estaba repartido en los notebooks 02 y 03. Para el paper hay que poder
  justificar cada número y que los modelos se comparen en igualdad de condiciones. El 0,031 es lo que separó a
  YOLO26n entrenado en la M4 y en la M5 con la misma configuración.

## 2026-11-23 · Faster R-CNN: 15 épocas sin corte temprano (tarea DE05)
- Qué se decidió: Faster R-CNN se entrena 15 épocas completas, con la tasa bajando en coseno hasta el 1 %, y
  se queda la época con mejor mAP50-95 en validación.
- Qué se descartó: máximo 40 épocas con paciencia 10, lo que decía la spec al principio.
- Por qué: con paciencia, el entrenamiento se cortó en la época 20 con la tasa todavía a la mitad. Con el plan
  completo, el mAP50-95 en validación pasó de 0,593 a 0,598. La diferencia es del orden de lo que varía entre
  épocas seguidas, así que no se presenta como una mejora. Se queda porque el plan de tasa se completa y tarda
  menos (57 minutos contra 75). Historiales: `prototipo/resultados/faster_rcnn_historial.csv` y
  `faster_rcnn_40ep_historial.csv`.

## 2026-11-22 · Faster R-CNN: variante, tamaño de entrada y cómo se mide (tarea DE05)
- Qué se decidió: el modelo 2 es `fasterrcnn_resnet50_fpn` de torchvision, pre-entrenado en COCO, con la
  imagen llevada a lado mayor de 640 px, como YOLO26. La época se elige por el mAP50-95 en validación y el
  umbral por el mejor F1 en validación, igual que en el notebook 02. El mAP se calcula con las funciones de
  Ultralytics (`box_iou` y `ap_per_class`), así los dos modelos se miden con la misma definición. El aumento
  es espejado horizontal y cambios de brillo, contraste y saturación.
- Qué se descartó: la versión v2 (más precisa, pero más pesada), el backbone MobileNet (cambiaría las etapas y
  el backbone a la vez), el tamaño por defecto de torchvision (800/1333, que mezclaría resolución con
  arquitectura) y pycocotools para medir (otra definición de mAP que la de YOLO26).
- Por qué: la comparación tiene que aislar una etapa contra dos. El aumento no es idéntico al de YOLO26
  porque torchvision no trae mosaico: es una diferencia que se anota en el paper y se iguala en DT06/DE06.
  DE05 se adelantó antes de cerrar DT06 y DE02, igual que DE04: si cambian, se vuelve a correr el notebook.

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
