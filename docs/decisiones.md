# Registro de decisiones

Acá van las decisiones que afectan a más de una tarea. Una entrada por decisión, la más nueva arriba.
Sirve para el paper (hay que justificar cada elección) y para la defensa.

Formato:

```
## AAAA-MM-DD · Título corto (tarea CÓDIGO)
- Qué se decidió:
- Qué se descartó:
- Por qué:
```

---

## 2026-11-17 · Solo patentes argentinas, motos incluidas (tarea SE01)
- Qué se decidió: el sistema lee y valida solo los formatos argentinos: autos y motos, viejo y
  Mercosur. Las motos se evalúan aparte. Una lectura que no encaja en ningún formato argentino se
  trata como no confiable.
- Qué se descartó: aceptar patentes Mercosur de otros países (Brasil, Uruguay, Paraguay).
- Por qué: el material propio se graba acá, así que los formatos extranjeros no se podrían evaluar.
  Con un solo país, el postproceso puede corregir confusiones de caracteres según la posición sin
  ambigüedad. Los datasets extranjeros igual sirven para entrenar el detector, porque la placa es la
  misma. Las motos pasan a trabajo futuro si no se juntan unas 100 imágenes antes del split.

## 2026-11-17 · Video grabado en una app de Streamlit (tarea SE01)
- Qué se decidió: la entrada es un video grabado que se sube a una app de Streamlit y se procesa
  en pantalla mientras se reproduce. Hay un solo vehículo por escena, coincidencia exacta con la
  lista de autorizados y un mensaje de reposicionamiento cuando la lectura no es confiable.
- Qué se descartó: procesar solo imágenes, procesar en tiempo real desde una cámara en vivo y
  usar un script de línea de comandos como demo.
- Por qué: con video tienen sentido el tracking y la votación, y la demo tiene que ser un video
  igual. La cámara en vivo agrega problemas de latencia que no suman al objetivo de la materia.
  La coincidencia exacta evita dejar pasar patentes parecidas. Se entrena en Colab y la app corre
  en una laptop, así que el OCR se corre solo sobre vehículos que todavía no tienen decisión.

## 2026-11-16 · Tema y enfoque del trabajo
- Qué se decidió: control de acceso vehicular con detección de patentes como eje central y OCR como
  complementario, más tracking con votación entre cuadros para la lectura en video.
- Qué se descartó: detección de baches con estimación de profundidad y detección de caídas con pose.
- Por qué: es la opción con menos riesgo de no llegar, se puede grabar material propio fácil y las
  métricas son claras (mAP para el detector, patente completa correcta y error por carácter para el OCR).
