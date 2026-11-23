# PI02 · Pipeline sobre una imagen

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 3

## Objetivo

Unir detección, recorte, OCR, postproceso y validación. Alcanza con los pesos de la prueba de humo.

## Depende de

- `DE03` Prueba de humo del entrenamiento
- `OC01` Recorte y preprocesado de la patente
- `OC02` Integrar el motor OCR A
- `OC04` Postproceso por formato de patente
- `PI01` Lista de autorizados y lógica de validación

## Entradas

- Una imagen BGR, más un detector, un OCR y un validador que respeten los contratos de `prototipo/contratos.py`.

## Salidas

- `prototipo/pipeline.py`: `procesar_imagen` devuelve un `Resultado` por patente (detección, recorte,
  lectura y decisión).
- `prototipo/app.py`: app de Streamlit para subir fotos y ver cada etapa.

## Criterios de aceptación

- [x] Una imagen entra y sale la patente leída con su decisión.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python pipeline.py           # con piezas falsas
.venv/bin/streamlit run app.py         # subir una foto
```

## Fuera de alcance

- Video, tracking y votación (PI03 y PI04).

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** El pipeline recibe las tres etapas como funciones, así se cambia de detector o de OCR sin tocarlo.
  Recorta con un margen del 5%. La app permite elegir el detector, el OCR y el umbral, y editar la lista.
- **Decisiones y por qué:** Las etapas se pasan como parámetros para que detección, OCR y validación avancen por separado.
- **Problemas encontrados:** OC01 figura como dependencia y no está cerrada: el recorte con margen está en `pipeline.recortar`,
  pero no hay una función probada sobre 20 recortes.
- **Resultados** (con el comando que los generó): `.venv/bin/python pipeline.py` corre de punta a punta con las piezas falsas. Verificación a mano de Martin
  (no es una métrica): fotos de validación pasadas por `procesar_imagen` con el YOLOv9 de base y fast-plate-ocr
  salen con caja, lectura y decisión.
- **Pendientes que quedaron:** Cerrar OC01.
