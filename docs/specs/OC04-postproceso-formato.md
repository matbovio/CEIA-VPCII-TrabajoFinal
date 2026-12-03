# OC04 · Postproceso por formato de patente

- **Estado de la spec:** implementada
- **Responsable:** Gonzalo
- **Horas estimadas:** 2,5

## Objetivo

Normalizar el texto, validar los cuatro formatos argentinos (auto viejo ABC123, auto Mercosur AB123CD, moto vieja y moto Mercosur) y corregir confusiones típicas (0/O, 1/I, 8/B) según la posición. Lo que no encaja en ningún formato se marca como no confiable.

## Depende de

- `SE06` Definir las interfaces entre módulos

## Entradas

- El texto crudo que devuelve cualquiera de los dos motores de OCR.

## Salidas

- `prototipo/postproceso.py`: `normalizar` (para el OCR) y `formato_exacto` (para lo que tipea una persona).
- `prototipo/tests/test_postproceso.py`.

## Criterios de aceptación

- [x] Función con casos de prueba para los cuatro formatos y para lecturas que no encajan.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q tests/test_postproceso.py
```

## Fuera de alcance

- Leer formatos de otros países.

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** Cuatro plantillas de letras (L) y dígitos (D). Se corrigen por posición las confusiones típicas (0/O,
  8/B, 1/I...), con 2 correcciones como máximo. Si dos formatos empatan, la lectura es no confiable.
  `formato_exacto` no corrige nada, porque a una persona que tipea no se le adivina la patente.
- **Decisiones y por qué:** Con un solo país, la corrección por posición no tiene ambigüedad. Ver `docs/decisiones.md`, 2026-11-17.
- **Problemas encontrados:** Dos:
  - El formato de moto vieja (`DDDLLL`) está marcado "A CONFIRMAR" en el código.
  - Martin probó tres lecturas reales en las que EasyOCR o Tesseract leen mal la franja: "HERCOSUR
    REPUBLICAARGENTINA AA459VU", "DULUED AG770WA FDRTEGARS" y "TUT952 ARGINIINA". Las tres dan no confiable,
    porque la franja mal leída no coincide con las palabras que se descartan.
- **Resultados** (con el comando que los generó): Los 25 tests del prototipo pasan (`.venv/bin/pytest -q`).
- **Pendientes que quedaron:** Propuesta para hablar con Gonzalo: descartar las palabras de 4 letras o más sin dígitos (ninguna
  patente tiene más de 3 letras seguidas) y buscar la patente dentro del texto en vez de pedir el largo exacto.
