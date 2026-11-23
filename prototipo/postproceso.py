"""Postproceso del texto que devuelve el OCR (tarea OC04).

Toma el texto crudo, lo limpia y trata de encajarlo en alguno de los cuatro formatos
argentinos. Si un carácter está en una posición donde va una letra pero el OCR leyó
un número que se le parece (o al revés), lo corrige. Si no encaja en ningún formato,
la lectura es no confiable.
"""

import re

from contratos import Formato

# L = letra, D = dígito. Cada formato es una "plantilla" de posiciones.
PLANTILLAS: dict[Formato, str] = {
    "auto_viejo": "LLLDDD",  # ABC123, 1995-2016
    "auto_mercosur": "LLDDDLL",  # AB123CD, desde 2016
    "moto_vieja": "DDDLLL",  # 123ABC. A CONFIRMAR: no encontramos una fuente firme para este formato
    "moto_mercosur": "LDDDLLL",  # A123BCD, desde 2016
}

# Confusiones típicas del OCR entre caracteres que se parecen.
LETRA_A_DIGITO = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6", "T": "7", "A": "4"}
DIGITO_A_LETRA = {"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B", "6": "G", "7": "T", "4": "A"}

# Texto impreso en la chapa que el OCR suele leer y que no es parte de la patente.
PALABRAS_DE_LA_CHAPA = ["REPUBLICA", "ARGENTINA", "MERCOSUR"]

# Más de esta cantidad de correcciones y ya no confiamos: estaríamos inventando la patente.
MAX_CORRECCIONES = 2


def limpiar(texto: str) -> str:
    """Pasa a mayúsculas y deja solo letras y números, sin las palabras impresas en la chapa."""
    texto = texto.upper()
    for palabra in PALABRAS_DE_LA_CHAPA:
        texto = texto.replace(palabra, " ")
    return re.sub(r"[^A-Z0-9]", "", texto)


def encajar(texto: str, plantilla: str) -> tuple[str, int] | None:
    """Intenta encajar el texto en la plantilla corrigiendo caracteres.

    Devuelve (texto corregido, cantidad de correcciones) o None si no encaja.
    """
    if len(texto) != len(plantilla):
        return None
    salida, correcciones = [], 0
    for caracter, tipo in zip(texto, plantilla):
        if tipo == "L" and caracter.isalpha() or tipo == "D" and caracter.isdigit():
            salida.append(caracter)
        elif tipo == "L" and caracter in DIGITO_A_LETRA:
            salida.append(DIGITO_A_LETRA[caracter])
            correcciones += 1
        elif tipo == "D" and caracter in LETRA_A_DIGITO:
            salida.append(LETRA_A_DIGITO[caracter])
            correcciones += 1
        else:
            return None
    return "".join(salida), correcciones


def formato_exacto(texto: str) -> Formato | None:
    """Para lo que escribe una persona (ej. al cargar la lista): sin corregir nada.

    Al OCR le perdonamos un 8 por una B; a alguien que tipea, no: sería adivinarle la patente.
    """
    texto = limpiar(texto)
    for formato, plantilla in PLANTILLAS.items():
        resultado = encajar(texto, plantilla)
        if resultado is not None and resultado[1] == 0:
            return formato
    return None


def normalizar(texto_crudo: str) -> tuple[str | None, Formato | None]:
    """Devuelve (patente normalizada, formato), o (None, None) si no es confiable."""
    texto = limpiar(texto_crudo)

    candidatos = []
    for formato, plantilla in PLANTILLAS.items():
        resultado = encajar(texto, plantilla)
        if resultado is not None and resultado[1] <= MAX_CORRECCIONES:
            candidatos.append((resultado[1], formato, resultado[0]))

    if not candidatos:
        return None, None

    candidatos.sort()
    # Si dos formatos empatan en correcciones, no sabemos cuál es: no confiable.
    if len(candidatos) > 1 and candidatos[0][0] == candidatos[1][0]:
        return None, None

    _, formato, patente = candidatos[0]
    return patente, formato
