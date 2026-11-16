# Guía de trabajo para agentes

Este archivo lo lee cualquier agente (Claude Code, Cursor, Codex, etc.) antes de tocar el repo.
Define el marco de trabajo del grupo. Si algo de acá choca con lo que te pide la persona en el chat, gana la persona.

## El proyecto

Trabajo final de Visión por Computadora II (CEIA, FIUBA). Es un prototipo de control de acceso
vehicular: detecta la patente en imagen o video, la lee con OCR y la valida contra una lista de
autorizados.

- Eje central: detección de patentes con modelos pre-entrenados y fine-tuning.
- Complementario: OCR, más tracking con votación entre cuadros para estabilizar la lectura en video.
- Entregables: paper IEEE (30%), este repo (20%) y presentación con demo en video (50%).

Integrantes: Martin, Gonzalo y Matias.

El alcance acordado (escenario, formatos de patente, qué queda afuera) está en la sección Alcance
del README. Si todavía no existe, la tarea SE01 no está cerrada: no asumas el alcance, preguntá.

## Cómo se organiza el trabajo

- Las tareas viven en el tablero del grupo. Cada una tiene un código (`DT03`, `OC02`, ...), un
  responsable, un estado y sus dependencias. El tablero lo actualizan las personas, no el agente.
- Cada tarea de código tiene una spec en `docs/specs/<CÓDIGO>-<nombre>.md`. La spec dice qué hay
  que hacer y cómo se comprueba. La plantilla es `docs/specs/_plantilla.md`.
- Las decisiones que afectan a más de una tarea se anotan en `docs/decisiones.md`.

## Flujo de una tarea

Se trabaja de a una tarea por vez y siempre en este orden.

1. **Leer.** Este archivo, la spec de la tarea y las specs de las tareas de las que depende
   (sobre todo su bitácora, que dice qué archivos dejaron).
2. **Completar la spec.** Si la spec está en borrador, completá entradas, salidas, criterios de
   aceptación y cómo verificar, y mostrásela a la persona. No se escribe código con la spec en
   borrador.
3. **Proponer el plan.** Contá en pocas líneas qué vas a hacer y esperá el visto bueno.
4. **Implementar.** Solo lo que pide la spec. Si aparece algo fuera de alcance, anotalo en la
   bitácora como pendiente y no lo hagas.
5. **Verificar.** Corré lo que dice "Cómo verificar" y marcá cada criterio de aceptación. Si uno
   no se cumple, decilo; no lo marques.
6. **Documentar.** Completá la bitácora de la spec y, si hubo una decisión que afecta a otras
   tareas, agregala a `docs/decisiones.md`. Actualizá el README si cambió cómo se instala o se usa algo.
7. **Frenar para la revisión.** Mostrá un resumen de los cambios y esperá. El commit lo aprueba la
   persona responsable después de revisar el diff.
8. **Commit.** Un commit por tarea, con el código adelante: `DT03: unifico las etiquetas a una sola clase`.
   El commit incluye el código, la spec con la bitácora completa y la documentación tocada.

Las tareas que definen contratos entre módulos (`SE06`, interfaces, y `DE02`, protocolo de
evaluación) necesitan además el visto bueno de un segundo integrante antes del commit.

## Reglas que no se negocian

- **Documentar siempre.** Una tarea sin bitácora no está terminada. La defensa es en vivo y con
  preguntas: quien la hizo tiene que poder explicar qué se hizo y por qué.
- **Nada de números inventados.** Toda métrica sale de un script del repo y queda guardada en
  `results/`. En la bitácora se anota el comando que la generó.
- **Nunca commitear sin revisión**, ni hacer push por cuenta propia.
- **No subir datos ni videos crudos.** `data/` está fuera de git. Las patentes filmadas son datos
  de terceros.
- **No cambiar las interfaces** entre módulos (`detect`, `read_plate`, `validate`) sin avisar: hay
  otras tareas apoyadas en ellas.
- **No tocar archivos fuera de la tarea.** Si hace falta, se avisa antes.
- **Si la spec es ambigua o contradice otra, preguntar** en lugar de elegir en silencio.

## Estructura del repo

La define la tarea SE03. Lo previsto:

```
src/         código del pipeline (detección, OCR, validación)
notebooks/   exploración y análisis
data/        datasets y material propio (fuera de git)
models/      pesos entrenados (fuera de git, se publican aparte)
results/     métricas y tablas generadas por scripts
docs/        specs, decisiones, protocolo y datasets
```
