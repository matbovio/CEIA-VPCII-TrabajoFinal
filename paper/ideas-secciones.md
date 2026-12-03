# Paper IEEE: idea de cada sección

Esqueleto del paper del trabajo final: qué va en cada sección. El `.tex` está en `paper/main.tex`.

- Formato: conferencia IEEE, en español, entre 4 y 6 páginas.
- La consigna pide: un caso real de 2018 en adelante en la introducción, al menos 5 conclusiones y al
  menos 5 referencias. También pide priorizar métricas y el porqué de cada decisión sobre la teoría.
- Caso real elegido: los peajes sin barreras de AUSA en las autopistas porteñas.

| Sección | Idea de lo que va |
|---|---|
| **Resumen** | En unas 150 palabras: el problema (acceso a un estacionamiento con barrera), la solución (detector ajustado con patentes argentinas, OCR, corrección por formato y votación en video) y los 2 o 3 mejores números: mAP del detector, patentes bien leídas y milisegundos por patente. |
| **I. Introducción** | Arranca con el contexto: un operador en la barrera cuesta plata, genera demoras y no deja registro, y automatizarlo es cada vez más común. Sigue con el caso de AUSA: desde 2019 las autopistas porteñas cobran sin barreras leyendo la patente con cámaras sobre la calzada, y desde 2025 la Perito Moreno no tiene cabinas. Ellos usan hardware dedicado; acá se busca lo mismo con una cámara, una laptop y modelos abiertos. Después, lo particular del caso argentino: dos formatos (viejo y Mercosur). Solo autos: las motos quedan como trabajo futuro porque el dataset no tiene ninguna. Cierra con el objetivo y los aportes en una lista corta. |
| **II-A. Alcance y escenario** | Un párrafo con las condiciones del sistema: cámara fija en la entrada, un vehículo por vez, solo patentes argentinas. Funciona de día y de noche (de noche con una luz que ilumine la patente). El video es grabado, pero se procesa al ritmo en que se reproduce, como si viniera de una cámara en vivo. Qué queda afuera: varios vehículos a la vez y conectar una cámara real. |
| **II-B. Conjunto de datos** | Se juntaron tres datasets públicos de Roboflow con patentes argentinas. El país se verificó leyendo las patentes, no por el título. Se sacaron las fotos repetidas para que no haya copias entre entrenamiento y prueba, y se dividió 70/15/15. Se cuenta qué se descartó y por qué (chilenos, cámaras de tránsito ilegibles, imágenes en mosaico). Va la tabla con las imágenes por fuente y partición. |
| **II-C. Arquitectura del sistema** | Se recorre la figura del pipeline etapa por etapa. Las etapas se conectan con interfaces fijas, así que se cambia de modelo sin tocar el resto. La corrección por formato arregla confusiones como 0/O u 8/B según la posición. Al final, los mensajes que ve el conductor: "Leyendo", "Acérquese" y "Permitido/Denegado". |
| **II-D. Selección de modelos** | El porqué de cada elección, que es lo que más pide la consigna. En detección se compara una arquitectura de una etapa (YOLO26) contra una de dos etapas (Faster R-CNN), con un YOLOv9 de terceros sin ajustar como punto de partida. En OCR se compara uno genérico (EasyOCR) contra uno especializado en patentes (fast-plate-ocr). Para cada caso, qué se descartó y por qué. |
| **II-E. Entrenamiento y protocolo** | Cómo se entrenó (épocas, tamaño de imagen, aumento de datos, hardware) y cómo se evaluó. La época y el umbral se eligen mirando validación, y el test se usa una sola vez al final. Se definen las métricas: mAP, precisión y recall para el detector, patente completa correcta y error por carácter para el OCR, y milisegundos por imagen. |
| **III-A. Detección** | La tabla comparando los tres detectores, con análisis: cuánto se gana ajustando con patentes argentinas frente al modelo de terceros y qué se paga en velocidad por usar dos etapas. Si hay lugar, una tabla chica de cuánto suma el aumento de datos. |
| **III-B. Lectura de caracteres** | La tabla de los dos OCR, con y sin corrección por formato. La idea es mostrar que el especializado lee mejor que el genérico y cuánto aporta la corrección por formato argentino. |
| **III-C. Latencia por patente** | Cuánto tarda una patente desde que entra la imagen hasta saber si está autorizada, separado por etapa. Muestra dónde está el cuello de botella (seguro el OCR o el detector) y que la consulta a la lista es despreciable. Se mide en la laptop donde corre la app. Como el video se muestra "en vivo", también importa si el sistema llega a procesar tantos cuadros por segundo como el video; si no llega, tiene que saltear cuadros. |
| **III-D. Evaluación en video** | Si hay videos: cuántos vehículos se decidieron bien, leyendo un solo cuadro contra votando entre varios, cuánto tarda en decidir y los FPS. Si no hay videos, esta sección se saca y pasa a trabajo futuro. |
| **III-E. Análisis de errores** | Una figura con 4 a 6 ejemplos de fallas agrupadas por causa: patente lejos, de costado, con reflejo, sucia o con poca luz. Sirve para explicar los límites del sistema con casos concretos. Si hay videos de noche, se compara cómo rinde de día y de noche con iluminación. |
| **IV. Conclusiones** | Al menos 5, cada una con su número. (1) El ajuste fino mejora X sobre el modelo de terceros. (2) Una etapa contra dos: cuál conviene para este caso. (3) El OCR especializado le gana al genérico. (4) La corrección por formato suma X puntos. (5) Corre en una laptop sin GPU en X ms por patente. (6) Cómo rinde de noche con iluminación frente a de día. (7) Limitaciones y trabajo futuro: varios vehículos a la vez y conectar una cámara real. |
| **Referencias** | Papers de los modelos (Faster R-CNN, YOLOv9, YOLO26, COCO), de lectura de patentes (Laroca), de las librerías de OCR, de los datasets y las 3 fuentes del caso AUSA. |

## Presupuesto de páginas

| Parte | Páginas |
|---|---|
| Resumen + Introducción | ~1 |
| Metodología (II) | ~2 |
| Resultados y análisis (III) | ~2 |
| Conclusiones | ~0,5 |
| Referencias | ~0,5 |
