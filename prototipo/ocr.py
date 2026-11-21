"""Los dos motores de OCR detrás del contrato read_plate (tareas OC02 y OC03).

Cada motor es una clase que se usa como función: motor(recorte) -> Lectura.
Los dos hacen lo mismo en dos pasos:
  1. correr su modelo sobre el recorte y obtener texto crudo + confianza,
  2. pasar ese texto por el postproceso de formato argentino.
Así el resto del sistema no sabe cuál motor se está usando.
"""

import cv2
import numpy as np

from contratos import Lectura
from postproceso import normalizar

CARACTERES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def armar_lectura(texto_crudo: str, confianza: float) -> Lectura:
    texto, formato = normalizar(texto_crudo)
    return Lectura(texto_crudo=texto_crudo, confianza=confianza, texto=texto, formato=formato)


class OcrEasy:
    """Motor A: EasyOCR, un OCR genérico (detecta líneas de texto y las lee con una CRNN)."""

    nombre = "EasyOCR"

    def __init__(self, gpu: bool = False):
        import easyocr  # se importa acá porque tarda en cargar y no siempre se usa

        # Solo inglés: alcanza para letras latinas y números, y el modelo es más chico.
        self.reader = easyocr.Reader(["en"], gpu=gpu, verbose=False)

    def __call__(self, recorte: np.ndarray) -> Lectura:
        # allowlist: solo devuelve estos caracteres, así no confunde una "O" con un "°" o un "@".
        cajas = self.reader.readtext(recorte, allowlist=CARACTERES)
        if not cajas:
            return armar_lectura("", 0.0)

        # Descartamos el texto chico: es lo impreso en la franja de la chapa ("REPUBLICA
        # ARGENTINA"), que en chapas angostas sale cortado y el postproceso no lo reconoce.
        alto = lambda caja: abs(caja[0][2][1] - caja[0][0][1])
        alto_max = max(alto(c) for c in cajas)
        # 0.75: los renglones de la patente tienen todos la misma altura, así que no se pierde nada.
        cajas = [c for c in cajas if alto(c) >= 0.75 * alto_max]

        # EasyOCR devuelve cada línea de texto por separado y sin orden garantizado.
        # Las ordenamos de arriba hacia abajo y de izquierda a derecha: en una moto
        # el renglón de arriba va primero.
        alto_medio = np.mean([alto(c) for c in cajas])

        def orden(caja):
            puntos = np.array(caja[0])
            centro_y, x_izq = puntos[:, 1].mean(), puntos[:, 0].min()
            return (round(centro_y / alto_medio), x_izq)  # mismo renglón si están a menos de un alto

        cajas = sorted(cajas, key=orden)
        texto = " ".join(c[1] for c in cajas)
        confianza = float(np.mean([c[2] for c in cajas]))
        return armar_lectura(texto, confianza)


class OcrFastPlate:
    """Motor B: fast-plate-ocr, un OCR entrenado específicamente con patentes.

    No busca líneas de texto: recibe la patente entera y devuelve los caracteres de una.
    """

    nombre = "fast-plate-ocr"

    def __init__(self, modelo: str = "cct-s-v2-global-model"):
        from fast_plate_ocr import LicensePlateRecognizer

        self.modelo = modelo
        self.recognizer = LicensePlateRecognizer(modelo, device="cpu")
        self.color = self.recognizer.config.image_color_mode  # "grayscale" o "rgb"

    def __call__(self, recorte: np.ndarray) -> Lectura:
        # La librería espera la imagen en el modo de color con el que se entrenó el modelo.
        if self.color == "grayscale":
            imagen = cv2.cvtColor(recorte, cv2.COLOR_BGR2GRAY)
        else:
            imagen = cv2.cvtColor(recorte, cv2.COLOR_BGR2RGB)

        prediccion = self.recognizer.run_one(imagen, return_confidence=True)
        # Da una probabilidad por carácter. Usamos el mínimo: una patente vale lo que su
        # carácter más dudoso, porque con uno mal leído ya no coincide con la lista.
        confianza = float(np.min(prediccion.char_probs)) if prediccion.char_probs is not None else 0.0
        return armar_lectura(prediccion.plate, confianza)
