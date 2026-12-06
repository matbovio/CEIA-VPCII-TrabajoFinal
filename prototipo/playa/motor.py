"""Los modelos de la app: cada cámara elige su detector, su umbral y su OCR.

Los modelos se cargan una sola vez y se comparten. Un modelo no se puede usar desde dos hilos a la vez, así que cada
uno tiene su candado: dos cámaras con el mismo detector se turnan, pero una con YOLO26 no espera a otra con
Faster R-CNN.

Los detectores se piden con una confianza mínima baja (PISO). Así la app puede mostrar también lo que el detector
vio por debajo del umbral, y el umbral se puede cambiar en vivo sin recargar nada.
"""

import threading
import time

import numpy as np

from catalogo import (DETECTORES, MODELOS_FAST, NOMBRES_DETECTOR, NOMBRES_OCR, OCRS, crear_detector, crear_ocr,
                      detector_disponible, umbral_por_defecto)
from contratos import Decision, Deteccion, Lectura
from deteccion import DetectorFotoRecortada
from estados import Parametros
from pipeline import recortar
from validacion import Validador

PISO = 0.10  # lo que el detector ve desde esta confianza se muestra; el umbral decide qué cuenta


class Modelos:
    def __init__(self, almacen):
        self.almacen = almacen
        self._cache: dict[tuple, tuple[object, threading.Lock]] = {}
        self._candado_cache = threading.Lock()
        self._candado_validador = threading.Lock()
        self._umbrales: dict[str, float] = {}
        self.configurar(almacen.ajustes())
        self.recargar_lista()
        # El modelo por defecto se carga al arrancar, así la primera cámara no espera.
        self.detectar(self.ajustes["detector"], np.zeros((64, 64, 3), dtype=np.uint8))

    # --- Carga --------------------------------------------------------------------------------------

    def _obtener(self, clave: tuple, crear) -> tuple[object, threading.Lock]:
        with self._candado_cache:
            if clave not in self._cache:
                self._cache[clave] = (crear(), threading.Lock())
            return self._cache[clave]

    @staticmethod
    def detector_usable(clave: str) -> str:
        """Sin los pesos propios (los dejan los notebooks 02 y 03) se usa la línea base, que se baja sola."""
        return clave if clave in DETECTORES and detector_disponible(clave) else "yolov9_base"

    def umbral_de_validacion(self, clave: str) -> float:
        if clave not in self._umbrales:
            self._umbrales[clave] = round(umbral_por_defecto(clave), 2)
        return self._umbrales[clave]

    def umbral(self, config: dict) -> float:
        """El umbral de una cámara: el suyo o, si no eligió, el de validación de su detector."""
        clave = self.detector_usable(config["detector"])
        return config["umbral"] if config.get("umbral") is not None else self.umbral_de_validacion(clave)

    # --- Inferencia ---------------------------------------------------------------------------------

    def detectar(self, clave: str, frame: np.ndarray) -> tuple[list[Deteccion], float]:
        """Todas las detecciones desde PISO, y cuánto tardó en ms."""
        clave = self.detector_usable(clave)
        detector, candado = self._obtener(("detector", clave), lambda: crear_detector(clave, PISO))
        with candado:
            inicio = time.perf_counter()
            detecciones = detector(frame)
            return detecciones, (time.perf_counter() - inicio) * 1000

    def leer(self, clave: str, modelo_fast: str, recorte: np.ndarray) -> Lectura:
        modelo_fast = modelo_fast if clave == "fast_plate" else ""
        ocr, candado = self._obtener(("ocr", clave, modelo_fast),
                                     lambda: crear_ocr(clave, modelo_fast or MODELOS_FAST[0]))
        with candado:
            return ocr(recorte)

    def validar(self, lectura: Lectura) -> Decision:
        with self._candado_validador:
            return self.validador(lectura)

    # --- Ajustes y lista ----------------------------------------------------------------------------

    def configurar(self, ajustes: dict) -> None:
        """Los ajustes generales: el modelo de las cámaras nuevas y los parámetros de la lectura en video."""
        self.ajustes = dict(ajustes)
        self.parametros = Parametros(
            votos_minimos=ajustes["votos_minimos"],
            confianza_minima=ajustes["confianza_minima"],
            ancho_minimo=ajustes["ancho_minimo"],
            cuadros_maximos=ajustes["cuadros_maximos"],
        )

    def recargar_lista(self) -> None:
        """Después de editar los vehículos autorizados: el Validador vuelve a leer la lista."""
        with self._candado_validador:
            self.validador = Validador(self.almacen.ruta_autorizadas, self.almacen.ruta_registro)
            self.titulares = self.almacen.titulares()

    def descripcion(self, config: dict) -> dict:
        detector = self.detector_usable(config["detector"])
        return {
            "detector": detector,
            "nombre_detector": NOMBRES_DETECTOR[detector],
            "umbral": round(self.umbral(config), 2),
            "umbral_validacion": self.umbral_de_validacion(detector),
            "ocr": config["ocr"],
            "nombre_ocr": NOMBRES_OCR[config["ocr"]],
            "modelo_fast": config["modelo_fast"] if config["ocr"] == "fast_plate" else None,
        }

    def opciones(self) -> dict:
        return {
            "detectores": [
                {"clave": clave, "nombre": NOMBRES_DETECTOR[clave], "disponible": detector_disponible(clave),
                 "umbral_validacion": self.umbral_de_validacion(clave) if detector_disponible(clave) else None}
                for clave in DETECTORES
            ],
            "ocrs": [{"clave": clave, "nombre": NOMBRES_OCR[clave]} for clave in OCRS],
            "modelos_fast": MODELOS_FAST,
            "piso": PISO,
        }

    @staticmethod
    def disponibles() -> list[str]:
        """Los detectores que se pueden comparar: los propios solo si están sus pesos."""
        return [clave for clave in DETECTORES if detector_disponible(clave)]

    # --- Laboratorio ---------------------------------------------------------------------------------

    def probar_foto(self, frame: np.ndarray, recortada: bool = False) -> dict:
        """Lo que hacía la app de fotos, con el modelo por defecto: cada etapa por separado, con sus tiempos.

        Usa su propio registro (salidas/registro_pruebas.csv) para no mezclar las pruebas con los accesos de la playa.
        """
        config = self.ajustes
        validador = Validador(self.almacen.ruta_autorizadas, self.almacen.ruta_registro_pruebas)
        if recortada:
            inicio = time.perf_counter()
            detecciones = DetectorFotoRecortada()(frame)
            ms_deteccion = (time.perf_counter() - inicio) * 1000
        else:
            detecciones, ms_deteccion = self.detectar(config["detector"], frame)
            umbral = self.umbral(config)
            detecciones = [d for d in detecciones if d.confianza >= umbral]
        filas, ms_ocr = [], 0.0
        for det in detecciones:
            recorte = recortar(frame, det.caja)
            inicio = time.perf_counter()
            lectura = self.leer(config["ocr"], config["modelo_fast"], recorte)
            ms_ocr += (time.perf_counter() - inicio) * 1000
            filas.append((det, recorte, lectura, validador(lectura)))
        return {"filas": filas, "ms_deteccion": ms_deteccion, "ms_ocr": ms_ocr, "modelo": self.descripcion(config)}
