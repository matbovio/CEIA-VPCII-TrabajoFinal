# OC03 · Integrar el motor OCR B

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 2,5

## Objetivo

PaddleOCR o un OCR específico de patentes, detrás de la misma interfaz, para poder comparar.

## Depende de

- `SE06` Definir las interfaces entre módulos
- `SE04` Dejar el entorno reproducible

## Entradas

- El recorte BGR de una patente.

## Salidas

- `prototipo/ocr.py`: clase `OcrFastPlate`, detrás de la misma interfaz que `OcrEasy`.

## Criterios de aceptación

- [x] Devuelve texto y confianza para un recorte.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python prueba_ocr.py
```

## Fuera de alcance

- PaddleOCR. Se descartó por la instalación pesada en Mac (ver `docs/decisiones.md`).

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** fast-plate-ocr, un OCR entrenado con patentes, con el modelo `cct-s-v2-global-model` por defecto. Lee la
  patente entera de una vez, sin buscar renglones. La confianza es la probabilidad del carácter más dudoso.
- **Decisiones y por qué:** De las dos opciones de la spec (PaddleOCR o un OCR específico de patentes) se eligió el específico.
  Ver `docs/decisiones.md`, 2026-11-18.
- **Problemas encontrados:** Ninguno en la prueba sintética.
- **Resultados** (con el comando que los generó): `.venv/bin/python prueba_ocr.py`: lee bien las 5 patentes sintéticas. No es una evaluación: la de verdad es OC05.
- **Pendientes que quedaron:** La evaluación con recortes reales y su texto real (DT10 y OC05).
