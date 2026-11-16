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

## 2026-11-16 · Tema y enfoque del trabajo
- Qué se decidió: control de acceso vehicular con detección de patentes como eje central y OCR como
  complementario, más tracking con votación entre cuadros para la lectura en video.
- Qué se descartó: detección de baches con estimación de profundidad y detección de caídas con pose.
- Por qué: es la opción con menos riesgo de no llegar, se puede grabar material propio fácil y las
  métricas son claras (mAP para el detector, patente completa correcta y error por carácter para el OCR).
