# OC02 · Integrar el motor OCR A

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 2

## Objetivo

EasyOCR detrás de la interfaz read_plate.

## Depende de

- `SE06` Definir las interfaces entre módulos
- `SE04` Dejar el entorno reproducible

## Entradas

- El recorte BGR de una patente.

## Salidas

- `prototipo/ocr.py`: clase `OcrEasy`, que devuelve una `Lectura` (texto crudo, confianza, texto normalizado y formato).

## Criterios de aceptación

- [x] Devuelve texto y confianza para un recorte.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/python prueba_ocr.py
```

## Fuera de alcance

- Evaluar con recortes reales (OC05).

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** EasyOCR en inglés y con `allowlist` A-Z y 0-9. Descarta el texto chico, que es la franja "REPÚBLICA
  ARGENTINA" (altura menor al 75% de la más alta), y ordena los renglones de arriba hacia abajo para las motos.
  La confianza es el promedio de las cajas.
- **Decisiones y por qué:** EasyOCR es el motor genérico de la comparación. Ver `docs/decisiones.md`, 2026-11-18.
- **Problemas encontrados:** Ninguno en la prueba sintética.
- **Resultados** (con el comando que los generó): `.venv/bin/python prueba_ocr.py`: lee bien las 5 patentes sintéticas. No es una evaluación: la de verdad es OC05.
- **Pendientes que quedaron:** La evaluación con recortes reales y su texto real (DT10 y OC05).
