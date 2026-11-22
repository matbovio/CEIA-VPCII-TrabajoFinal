# DT05 · Fijar el split train/val/test sin fugas

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 1,5

## Objetivo

Usar semilla fija. Cuidar que cuadros de una misma escena o del mismo auto no caigan en splits distintos.

## Depende de

- `DT03` Unificar etiquetas a una sola clase patente
- `DT04` Análisis exploratorio del dataset
- `DT11` Conseguir imágenes de motos argentinas

## Entradas

- Las imágenes y etiquetas unificadas de DT03.

## Salidas

- `prototipo/datos_entrenamiento/dataset_patentes/`: imágenes y etiquetas por split, en formato YOLO
  (fuera de git).
- `prototipo/datos/split/manifiesto.csv`: una fila por imagen, con su origen, su split y cuántas patentes tiene.
- `prototipo/datos/split/resumen.csv`: conteos por dataset y por split.

Los dos CSV se copian del notebook 01 y quedan versionados.

## Criterios de aceptación

- [x] Archivos de split versionados y conteos por split.

## Cómo verificar

Correr el notebook 01 (ver DT02) y comparar con lo versionado. El diff tiene que salir vacío:

```bash
diff datos_entrenamiento/dataset_patentes/manifiesto.csv datos/split/manifiesto.csv
```

## Fuera de alcance

- Un set de prueba propio con videos (DE01 y DE10).

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** Gonzalo deja una sola copia de cada foto: mismo nombre original de Roboflow, o hash perceptual (dHash
  de 256 bits) a una distancia de 15 o menos. Después divide 70/15/15 por dataset, con semilla 42. Martin versionó
  el manifiesto y el resumen.
- **Decisiones y por qué:** No se usan los splits de Roboflow, que cada autor armó sin cuidar las fugas. El split se hace por
  dataset para que los tres aparezcan en train, val y test. Ver `docs/decisiones.md`, 2026-11-18.
- **Problemas encontrados:** DT04 (EDA) y DT11 (motos) figuraban como dependencias y no se hicieron antes del split. El notebook
  cuenta 0 motos porque ningún dataset las marca, pero en la grilla de DT03 aparecen al menos tres.
- **Resultados** (con el comando que los generó): De 937 imágenes quedan 887 fotos distintas: se sacaron 50 copias, con 9 pares detectados por hash
  (3 entre datasets). Quedan 620 en train, 133 en val y 134 en test, lo mismo que informó Gonzalo. Martin lo
  reprodujo con el comando de DT02.
- **Pendientes que quedaron:** Decidir en grupo el punto de corte de motos del Alcance, con las motos contadas a mano (DT11).
