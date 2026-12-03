"""Métricas para evaluar el OCR (tarea OC05).

- distancia: cuántos caracteres hay que agregar, borrar o cambiar para pasar de un texto al otro
  (distancia de Levenshtein).
- cer: esa distancia dividida por el largo del texto real (Character Error Rate). 0 es perfecto; puede
  pasar de 1 si la lectura tiene muchos caracteres de más.
"""


def distancia(leido: str, real: str) -> int:
    # Programación dinámica fila por fila: anterior[j] es la distancia entre leido[:i-1] y real[:j].
    anterior = list(range(len(real) + 1))
    for i, a in enumerate(leido, start=1):
        actual = [i]
        for j, b in enumerate(real, start=1):
            actual.append(min(
                anterior[j] + 1,  # borrar a
                actual[j - 1] + 1,  # agregar b
                anterior[j - 1] + (a != b),  # cambiar a por b (gratis si son iguales)
            ))
        anterior = actual
    return anterior[-1]


def cer(leido: str, real: str) -> float:
    if not real:
        raise ValueError("el texto real no puede estar vacío")
    return distancia(leido, real) / len(real)
