# DT03 · Unificar etiquetas a una sola clase patente

- **Estado de la spec:** lista
- **Responsable:** Gonzalo
- **Horas estimadas:** 2

## Objetivo

Script que remapea o descarta las clases que sobran. Revisar 50 imágenes a ojo para confirmar que las cajas quedaron bien.

## Depende de

- `DT02` Elegir el dataset y descargarlo versionado

## Entradas

- `prototipo/datos_entrenamiento/crudos/`, de DT02.

## Salidas

- `prototipo/notebooks/01_dataset.ipynb`, sección 4 (todas las clases pasan a `patente` y los polígonos a
  caja) y sección 8 (grilla de 50 imágenes al azar con sus cajas).
- `prototipo/datos_entrenamiento/dataset_patentes/labels/`, con todas las etiquetas en la clase 0 (fuera de git).

## Criterios de aceptación

- [ ] Script en src/data y una muestra visual verificada. **No se cumple todavía:** la muestra visual está
      verificada, pero el código está en `prototipo/notebooks/01_dataset.ipynb` y `src/` no existe hasta SE03.

## Cómo verificar

Correr el notebook 01 (ver DT02) y revisar a ojo la grilla de la sección 8 (semilla 42).

## Fuera de alcance

- Corregir anotaciones a mano.

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** Gonzalo pasó todas las clases a una sola, `patente` (clase 0): `patentes` de 8aydr y los textos de
  patente que obs9r usa como nombre de clase. Las etiquetas en polígono (8aydr) pasan a la caja que las encierra.
  Martin revisó la grilla de 50 imágenes.
- **Decisiones y por qué:** Una sola clase, como pidió el profesor. `clases_ignorar` y `clases_moto` quedan en el código por
  si se suma un dataset que marque el vehículo entero.
- **Problemas encontrados:** En la grilla de 50, 47 cajas están bien sobre la patente. Hay tres cosas para anotar:
  - `xenon__00354` (val): es una captura de pantalla de un celular y la caja parece cubrir el auto entero.
  - `xenon__00634` (val): es una ilustración con plantillas de patentes de Venezuela, Brasil, Uruguay y
    Paraguay, no una foto argentina.
  - Aparecen motos (`xenon__00173`, `xenon__00131`, `8aydr__00111`), pero ningún dataset las marca como moto.
- **Resultados** (con el comando que los generó): Grilla revisada: figura 2 de la copia ejecutada del notebook 01 (`corridas/notebook_dataset/`, fuera de git).
- **Pendientes que quedaron:** Decidir en grupo si `xenon__00354` y `xenon__00634` se sacan de validación, porque afectan las
  métricas de val. Marcar las motos (DT11).
