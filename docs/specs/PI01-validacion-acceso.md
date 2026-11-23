# PI01 · Lista de autorizados y lógica de validación

- **Estado de la spec:** lista
- **Responsable:** Gonzalo
- **Horas estimadas:** 2

## Objetivo

CSV de patentes autorizadas, coincidencia exacta con la lectura final y registro de cada decisión con patente, hora, confianza y decisión.

## Depende de

- `SE06` Definir las interfaces entre módulos

## Entradas

- La `Lectura` que devuelve el OCR.
- `prototipo/datos/autorizadas.csv`, con una columna `patente`.

## Salidas

- `prototipo/validacion.py`: clase `Validador`.
- `prototipo/salidas/registro.csv`: hora, patente, confianza y decisión (fuera de git, porque tiene patentes de terceros).
- `prototipo/tests/test_validacion.py`.

## Criterios de aceptación

- [ ] validate(texto) funciona y escribe el registro. **Pendiente de SE06:** la validación funciona y escribe el
      registro, pero la firma quedó `validate(lectura)` en vez de `validate(texto)`, para poder registrar la
      confianza. El grupo tiene que acordar la firma.

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q tests/test_validacion.py
```

## Fuera de alcance

- La decisión una vez por vehículo en video, que depende de la votación (PI04).

## Bitácora

Bitácora armada por Martin a partir de lo que dejó Gonzalo en la rama `prototipo/mockup-pipeline` (commit `13d7b00`), con lo que Martin verificó el 22/11/2026. Gonzalo: revisala y corregí lo que haga falta.

- **Qué se hizo:** Coincidencia exacta con la lista. Una lectura sin formato da `no_confiable` y nunca `denegado`, como
  dice el Alcance. Cada decisión se agrega al CSV de registro. La lista se puede editar con `agregar` y `sacar`.
- **Decisiones y por qué:** La coincidencia exacta evita dejar pasar patentes parecidas. Ver `docs/decisiones.md`, 2026-11-17.
- **Problemas encontrados:** Ninguno.
- **Resultados** (con el comando que los generó): `.venv/bin/pytest -q tests/test_validacion.py` pasa. Verificación a mano de Martin (no es una métrica): con
  fotos de validación pasadas por `procesar_imagen`, cada decisión quedó escrita en el registro.
- **Pendientes que quedaron:** Confirmar en grupo la firma de `validate` (SE06).
