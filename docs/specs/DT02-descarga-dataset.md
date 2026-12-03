# DT02 · Elegir el dataset y descargarlo versionado

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 1

## Objetivo

Decidir con la tabla en mano. Bajarlo en formato YOLO y anotar el enlace y la versión exacta.

## Depende de

- `DT01` Relevar datasets candidatos en Roboflow

## Entradas

- Roboflow Universe, versiones fijas:
  - [xenon v1](https://universe.roboflow.com/xenon-bo5e9/patentes-argentinas-master/dataset/1)
  - [8aydr v1](https://universe.roboflow.com/patentes-8aydr/patentes-argentinas-ma7n9/dataset/1)
  - [obs9r v2](https://universe.roboflow.com/patentes-obs9r/patentes-n81go/dataset/2)
- La API key de Roboflow en la variable de entorno `ROBOFLOW_API_KEY` (o en los secretos de Colab).

## Salidas

- `prototipo/notebooks/01_dataset.ipynb`, secciones 2 y 3: qué datasets se usan, por qué y la descarga en
  formato YOLO a `prototipo/datos_entrenamiento/crudos/` (fuera de git).
- `README.md`: sección Datasets con los enlaces y las versiones.

## Criterios de aceptación

- [x] Hay un script o instrucciones de descarga en el repo y el enlace está en el README.

## Cómo verificar

Con `ROBOFLOW_API_KEY` cargada en el entorno, desde `prototipo/`:

```bash
mkdir -p corridas/notebook_dataset
.venv/bin/python herramientas/correr_notebook.py notebooks/01_dataset.ipynb notebooks corridas/notebook_dataset
```

## Fuera de alcance

- Los datasets chilenos (benja y miproyecto): quedan preparados en el notebook, apagados con `USAR_EXTRANJEROS = False`.

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** Gonzalo revisó ocho datasets de Universe con el MCP de Roboflow, recortando y leyendo patentes para
  confirmar el país, y fijó tres argentinos con su versión exacta. El notebook 01 los baja en formato YOLO. Martin
  agregó los enlaces al README.
- **Decisiones y por qué:** Ver `docs/decisiones.md`, entrada del 2026-11-18 "Datasets del detector". Las versiones se fijan
  a mano para que el dataset no cambie si el autor sube una nueva.
- **Problemas encontrados:** Varias versiones de Universe traen el aumento ya aplicado (copias de una misma foto). Se resuelve en DT05.
- **Resultados** (con el comando que los generó): 937 imágenes bajadas: xenon 656, 8aydr 146 y obs9r 135. Martin lo reprodujo con el comando de
  "Cómo verificar".
- **Pendientes que quedaron:** El notebook está en `prototipo/notebooks/`; se mueve a `notebooks/` cuando se haga SE03.
