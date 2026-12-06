# PI04 · Votación temporal por vehículo

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 2

## Objetivo

Leer la patente en los cuadros de un mismo ID y quedarse con la lectura más votada. El OCR se corre solo mientras el vehículo no tiene decisión, para no frenar la app en CPU.

## Depende de

- `PI03`: el ID de cada vehículo (`prototipo/seguimiento.py`).
- `OC02`, `OC03` y `OC04`: la `Lectura` que devuelve `read_plate`, con el texto ya normalizado y su formato.

## Entradas

- Las `Lectura` de un mismo vehículo, una por cuadro.

## Salidas

- `prototipo/votacion.py`: la clase `Votacion`.
  - Una lectura vota solo si tiene formato argentino y su confianza llega a la mínima.
  - La votación se decide cuando la lectura más votada junta los votos mínimos y supera a la segunda.
  - Devuelve la lectura ganadora como una `Lectura`, para pasársela a `validate` sin cambiar el contrato.
- `prototipo/tests/test_votacion.py`.

## Criterios de aceptación

- [x] Una sola lectura final por vehículo.
- [x] Las lecturas sin formato o con confianza baja no votan, y un empate no decide (test).
- [x] Una vez decidido el vehículo, no se vuelve a correr el OCR (lo comprueba el test de PI09).

## Cómo verificar

Desde `prototipo/`:

```bash
.venv/bin/pytest -q tests/test_votacion.py tests/test_estados.py
```

## Fuera de alcance

- Votar carácter por carácter: se vota la patente entera.
- Elegir los parámetros con datos (PI06). Se arranca con 3 votos y una confianza de 0,5, y se pueden cambiar desde la
  app.

## Bitácora

- **Qué se hizo:**
  - `Votacion` cuenta las lecturas de un mismo vehículo y decide cuando una junta los votos mínimos.
  - La ganadora sale como una `Lectura`, con la confianza media de sus votos. Así `validate` la recibe igual que la
    de una foto y el contrato no cambia.
- **Decisiones y por qué:**
  - **Se vota la patente entera, ya normalizada por el postproceso (OC04).** Es más simple de explicar que votar
    carácter por carácter, y con el formato fijo una lectura con un carácter mal casi nunca encaja.
  - **Solo votan las lecturas con formato argentino y una confianza de 0,5 o más.** Una lectura sin formato no se
    puede validar (Alcance).
  - **Se decide con 3 votos y le tiene que ganar a la segunda.** Un empate no decide.
  - Los parámetros se pueden cambiar desde la app y se eligen con datos en PI06.
- **Problemas encontrados:**
  - Procesando uno de cada 4 cuadros, el OCR leyó una vez la patente con la primera letra cambiada. La votación la
    dejó afuera: 3 votos contra 1.
- **Resultados** (con el comando que los generó):
  - `.venv/bin/pytest -q tests/test_votacion.py tests/test_estados.py`: 12 tests, pasan.
  - Comando: `.venv/bin/python herramientas/procesar_video.py <video> --cada N`, con N de 1 a 4.
    - En los cuatro casos el auto se decide con 3 votos iguales.
    - El OCR se corre en 4 o 5 cuadros, de 65 a 285 en los que se ve la patente: mientras está lejos no se lee (PI09),
      y una vez decidido, tampoco.
- **Pendientes que quedaron:**
  - Elegir los votos mínimos y la confianza mínima con los videos propios (PI06).
