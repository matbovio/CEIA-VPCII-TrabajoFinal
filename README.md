# CEIA-VPCII-TrabajoFinal

Trabajo final de Visión por Computadora II (CEIA, FIUBA): prototipo de control de acceso vehicular.
El sistema detecta la patente en un video, la lee con OCR y decide si el vehículo puede pasar
comparándola con una lista de autorizados.

Integrantes: Martin, Gonzalo y Matias.

## Alcance

### Qué hace

- **Entrada:** un video grabado que se sube a una app de Streamlit. La app lo procesa al ritmo en
  que se reproduce, como si viniera de una cámara en vivo, y muestra en pantalla la patente
  detectada, la lectura y la decisión. Al terminar ofrece el video procesado para verlo de nuevo o
  descargarlo.
- **Escenario:** entrada de un estacionamiento con barrera. Cámara fija, de día o de noche (de noche,
  con una luz que ilumine la patente), vehículo que se acerca despacio, de frente o de atrás. Un solo
  vehículo por escena.
- **Patentes:** solo argentinas y solo de autos: formato viejo (`ABC 123`) y Mercosur (`AB 123 CD`).
- **Lectura en video:** cada vehículo se sigue con tracking y su patente se lee en varios cuadros.
  La lectura final sale de una votación entre esos cuadros.
- **Decisión:** se compara la lectura final con la lista de autorizados, con coincidencia exacta.
  Se decide una vez por vehículo, no cuadro por cuadro. La lista se puede editar desde la app.
- **Estados que se muestran en pantalla:**
  1. *Leyendo…*: hay una patente detectada y se están juntando votos.
  2. *Detenga el vehículo / Acérquese a la cámara*: pasaron varios cuadros y la lectura todavía no
     es confiable, o la patente se ve demasiado chica.
  3. *Permitido* o *Denegado*: la votación llegó a una lectura confiable.
- **Lectura no confiable:** si la lectura no tiene ningún formato argentino (una patente extranjera,
  una placa tapada o un carácter de más), se trata como no confiable y se muestra el mensaje del
  estado 2. Nunca se deniega directamente por eso.
- **Registro:** cada decisión se guarda en un CSV con la patente, la hora, la confianza y la decisión.

### Dónde corre

- El entrenamiento se hace en notebooks con GPU (Colab).
- La app y la inferencia corren en una laptop. Los FPS que se logren en esa máquina se informan
  como resultado y se comparan con los del video, porque para verse "en vivo" la app tiene que
  seguir su ritmo.

### Qué queda afuera

- Conectar una cámara real (webcam o cámara IP): el "en vivo" se simula con video grabado.
- Escenas de noche sin iluminación sobre la patente.
- Varios vehículos a la vez en la misma escena.
- Motos: el dataset tiene pocas fotos de motos (al menos 21 de 887), así que pasan a trabajo futuro (ver el
  punto de corte más abajo).
- Patentes de otros países. Los datasets extranjeros con placa Mercosur se pueden usar para entrenar
  el detector, pero el sistema no lee ni valida esos formatos.
- Varias cámaras.
- El control físico de la barrera.
- Publicar la app en internet: corre local.

### Supuestos y puntos de corte

- **Motos:** si al momento de armar el split (DT05) no hay al menos unas 100 imágenes de motos con
  patente argentina, las motos pasan a trabajo futuro y el resto del alcance no cambia.
  **Resultado:** el split tiene al menos 21 patentes de motos, 19 de ellas en el test (el notebook 01 contó 0,
  pero el conteo estaba mal; ver DT10), así que las motos quedan fuera.
- **Mensaje de reposicionamiento:** en un video ya grabado nadie reacciona al mensaje. En la demo
  muestra cómo se comportaría el sistema en la barrera, y así se va a explicar en el paper.
- **Material filmado:** los videos propios tienen patentes de terceros. No se suben al repo y en el
  paper se usan patentes propias o difuminadas.

## Datasets

El detector se entrena con tres datasets argentinos de Roboflow Universe, con la versión fijada:

| Dataset | Versión | Enlace |
|---|---|---|
| xenon | 1 | [patentes-argentinas-master](https://universe.roboflow.com/xenon-bo5e9/patentes-argentinas-master/dataset/1) |
| 8aydr | 1 | [patentes-argentinas-ma7n9](https://universe.roboflow.com/patentes-8aydr/patentes-argentinas-ma7n9/dataset/1) |
| obs9r | 2 | [patentes-n81go](https://universe.roboflow.com/patentes-obs9r/patentes-n81go/dataset/2) |

`prototipo/notebooks/01_dataset.ipynb` los baja, los unifica en una sola clase, saca las fotos repetidas y arma
el split: 887 fotos, 620 de train, 133 de val y 134 de test. El split queda versionado en
`prototipo/datos/split/`. Por qué se eligieron estos tres está en `docs/decisiones.md`.
