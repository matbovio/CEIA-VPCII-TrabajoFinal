# DE06 · Comparar con y sin augmentation

- **Estado de la spec:** implementada
- **Responsable:** Martin
- **Horas estimadas:** 3

## Objetivo

Repetir el entrenamiento de uno de los modelos sin augmentation para medir cuánto aporta.

## Depende de

- `DE04`: YOLO26n entrenado con el aumento por defecto de Ultralytics, en la Mac M5. Sus resultados están en
  `prototipo/resultados/yolo26n_val.csv` y sus pesos en `prototipo/modelos/yolo26n_patentes.pt`.
- `DE07`: `prototipo/herramientas/evaluar_detectores.py`, para el número en test.
- `DT06` (el aumento propio) sigue en borrador. Este experimento mide el aumento que usan hoy los modelos. Ver la
  decisión 2.

## Entradas

- `prototipo/notebooks/02_yolo26.ipynb` y el mismo dataset que DE04: 620 fotos de train y 133 de validación.

## Salidas

- `prototipo/notebooks/02_yolo26.ipynb`: suma la variable `AUMENTO`. Con `AUMENTO=no` apaga todas las
  transformaciones y guarda el modelo como `yolo26n_sin_aumento`. Con `si`, el valor por defecto, hace lo mismo que
  antes. Toca el notebook de DE04, así que se avisa acá.
- `prototipo/resultados/yolo26n_sin_aumento_val.csv` y `yolo26n_sin_aumento_umbrales_val.csv`.
- `prototipo/resultados/yolo26n_sin_aumento_historial.csv`: las curvas por época, una copia del `results.csv` de
  Ultralytics, igual que en DE04.
- Una fila `yolo26n_sin_aumento` en `prototipo/resultados/evaluacion_publico_test.csv` (DE07).
- `docs/decisiones.md`: si se queda el aumento o no.

## Decisiones

1. **El modelo es YOLO26n.** Es el modelo 1 (DE04), y la tarea depende de él. Su aumento por defecto es el más
   fuerte de los dos: mosaico, escala, desplazamiento, espejado y color. Por eso es donde más se puede notar.
2. **Se mide el aumento que usan hoy los modelos**, el de Ultralytics por defecto, porque DT06 todavía no definió
   el propio. Cuando lo defina, se repite con el mismo interruptor: `AUMENTO=no` queda como referencia.
3. **Todo lo demás queda igual:** las mismas épocas, la misma paciencia, la misma semilla y la misma máquina (M5).
   Solo cambia el aumento.

## Criterios de aceptación

- [x] `AUMENTO=no` apaga todas las transformaciones: color, geometría, espejado, mosaico, mixup, cutmix y
      copy-paste. Las que usó el entrenamiento quedan en el `args.yaml` de la corrida.
- [x] Con `AUMENTO=si`, el notebook hace lo mismo que antes: mismo nombre y mismos argumentos de entrenamiento.
- [x] La comparación usa los números de validación para decidir y los del test (DE07) solo para informar.
- [x] La conclusión respeta el protocolo: si la diferencia no supera el margen de ruido (hoy 0,031 de mAP50-95), no
      se presenta como mejora.

## Cómo verificar

Desde `prototipo/`:

```bash
ETAPA=completo AUMENTO=no caffeinate -is .venv/bin/python herramientas/correr_notebook.py notebooks/02_yolo26.ipynb notebooks corridas/notebook_yolo26_sin_aumento
grep -E "^(mosaic|fliplr|hsv_|scale|translate)" corridas/yolo26n_sin_aumento/args.yaml
.venv/bin/python herramientas/evaluar_detectores.py --split val --modelos yolo26n_sin_aumento
.venv/bin/python herramientas/evaluar_detectores.py --split test --modelos yolo26n_sin_aumento
```

## Fuera de alcance

- Definir el aumento propio (DT06).
- Repetir el experimento con Faster R-CNN.

## Bitácora

- **Qué se hizo:**
  - Se sumó la variable `AUMENTO` al notebook 02.
  - Se entrenó YOLO26n sin aumento en la M5.
  - Se evaluó con el script de DE07: en validación como control, y en test una sola vez.
- **Decisiones y por qué:**
  - **Se mantiene el aumento.** En validación, que es donde se decide, sin aumento el modelo pierde 0,085 de
    mAP50-95. Eso es casi tres veces el margen de ruido del protocolo, que es de 0,031.
  - **El test confirma la decisión pero no la tomó:** sin aumento pierde 0,066.
- **Problemas encontrados:**
  - **Con el umbral elegido, en el test los dos modelos dan el mismo F1:** 0,851 sin aumento y 0,850 con aumento.
    El aumento se nota sobre todo en el mAP50-95, es decir, en lo bien que la caja se ajusta a la patente, y en
    validación.
  - **Que la caja ajuste mejor importa para el sistema:** el recorte que lee el OCR sale de esa caja.
  - **Las corridas difieren en algo más que el aumento:** como en DE04, MPS no es determinista y cada corrida
    corta por paciencia en una época distinta. Pero la diferencia (0,085) supera de lejos la variación entre
    corridas equivalentes (0,031).
- **Resultados** (con el comando que los generó):
  - **Entrenamiento:**
    `ETAPA=completo AUMENTO=no caffeinate -is .venv/bin/python herramientas/correr_notebook.py notebooks/02_yolo26.ipynb notebooks corridas/notebook_yolo26_sin_aumento`.
    Tardó 33,3 minutos en la M5 y la paciencia cortó en la época 69. En el `args.yaml`, todas las transformaciones
    quedaron en 0 y el resto es igual al de DE04.
  - **Comparación:**

    | YOLO26n | Época | Validación: mAP50 / mAP50-95 | Validación: F1 con su umbral | Test: mAP50 / mAP50-95 | Test: F1 con su umbral |
    |---|---|---|---|---|---|
    | Con aumento (DE04) | 44 de 64 | 0,901 / 0,638 | 0,915 (umbral 0,40) | 0,848 / 0,536 | 0,850 |
    | Sin aumento | 49 de 69 | 0,824 / 0,553 | 0,862 (umbral 0,55) | 0,825 / 0,470 | 0,851 |

  - **De dónde sale cada número:**
    - Validación: `resultados/yolo26n_val.csv`, `yolo26n_sin_aumento_val.csv` y sus `_umbrales_val.csv`. En
      validación, con aumento tiene error en 20 de las 133 fotos, y sin aumento en 30.
    - Test: `resultados/evaluacion_publico_test.csv`, con
      `.venv/bin/python herramientas/evaluar_detectores.py --split test --modelos yolo26n_sin_aumento`.
    - Control del script en validación: −0,003 de mAP50 y +0,005 de mAP50-95 contra el notebook.
- **Pendientes que quedaron:**
  - Repetir el experimento cuando DT06 defina el aumento propio: con el aumento de DT06 contra `AUMENTO=no`.
