"""Prueba de humo de los dos OCR con patentes dibujadas por computadora.

NO es una evaluación: las patentes sintéticas son mucho más fáciles que una foto real.
Sirve para comprobar que los dos motores corren, respetan el contrato y pasan por el
postproceso. La evaluación de verdad es OC05, con recortes reales.

Uso:  .venv/bin/python prueba_ocr.py
"""

import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ocr import OcrEasy, OcrFastPlate

FUENTE = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
SALIDA = Path(__file__).parent / "salidas" / "ocr_sinteticas"


def dibujar_mercosur(renglones: list[str], ancho=400, alto=130) -> np.ndarray:
    """Chapa blanca con la franja azul de arriba y el texto en negro."""
    img = Image.new("RGB", (ancho, alto), "white")
    d = ImageDraw.Draw(img)
    franja = int(alto * 0.22)
    d.rectangle([0, 0, ancho, franja], fill=(0, 51, 153))
    d.text((ancho / 2, franja / 2), "REPUBLICA ARGENTINA", font=ImageFont.truetype(FUENTE, franja - 8), fill="white", anchor="mm")
    tam = int((alto - franja) / len(renglones) * 0.8)
    fuente = ImageFont.truetype(FUENTE, tam)
    paso = (alto - franja) / len(renglones)
    for i, r in enumerate(renglones):
        d.text((ancho / 2, franja + paso * (i + 0.5)), r, font=fuente, fill="black", anchor="mm")
    d.rectangle([0, 0, ancho - 1, alto - 1], outline="black", width=3)
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def dibujar_vieja(texto: str, ancho=400, alto=130) -> np.ndarray:
    """Chapa negra con letras blancas, como el formato 1995-2016."""
    img = Image.new("RGB", (ancho, alto), "black")
    d = ImageDraw.Draw(img)
    d.text((ancho / 2, alto / 2), texto, font=ImageFont.truetype(FUENTE, int(alto * 0.6)), fill="white", anchor="mm")
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def ensuciar(img: np.ndarray, semilla=0) -> np.ndarray:
    """Imita una foto real: chica, movida, con ruido y un poco inclinada."""
    rng = np.random.default_rng(semilla)
    h, w = img.shape[:2]
    origen = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    destino = (origen + rng.uniform(-0.06, 0.06, origen.shape) * [w, h]).astype(np.float32)
    img = cv2.warpPerspective(img, cv2.getPerspectiveTransform(origen, destino), (w, h), borderValue=(128, 128, 128))
    img = cv2.resize(img, (w // 3, h // 3))  # patente lejana: pocos píxeles
    img = cv2.GaussianBlur(img, (3, 3), 0)
    ruido = rng.normal(0, 12, img.shape)
    return np.clip(img + ruido, 0, 255).astype(np.uint8)


CASOS = [
    ("auto Mercosur", "AB123CD", dibujar_mercosur(["AB 123 CD"])),
    ("auto viejo", "ABC123", dibujar_vieja("ABC 123")),
    ("moto Mercosur", "A123BCD", dibujar_mercosur(["A 123", "BCD"], ancho=220, alto=200)),
    ("auto Mercosur sucia", "AC456DE", ensuciar(dibujar_mercosur(["AC 456 DE"]))),
    ("auto viejo sucia", "GHJ789", ensuciar(dibujar_vieja("GHJ 789"), semilla=1)),
]


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    motores = [OcrEasy(), OcrFastPlate()]

    for nombre, real, img in CASOS:
        cv2.imwrite(str(SALIDA / f"{real}.png"), img)
        print(f"\n{nombre}  (real: {real}, {img.shape[1]}x{img.shape[0]} px)")
        for motor in motores:
            motor(img)  # la primera corrida es más lenta (calentamiento): no la medimos
            t0 = time.perf_counter()
            lectura = motor(img)
            ms = (time.perf_counter() - t0) * 1000
            ok = "OK " if lectura.texto == real else "MAL"
            print(f"  {ok} {motor.nombre:15s} crudo={lectura.texto_crudo!r:28s} -> {lectura.texto} "
                  f"({lectura.formato}, conf {lectura.confianza:.2f}, {ms:.0f} ms)")
