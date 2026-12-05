"""Seguimiento de patentes entre cuadros (tarea PI03).

Usa ByteTrack de Ultralytics sobre las detecciones de cualquier detector, no solo de YOLO. ByteTrack predice con un
filtro de Kalman dónde va a estar cada patente en el cuadro siguiente y la asocia con la detección que más se le
superpone. Así cada patente conserva su ID mientras el vehículo se acerca.

ByteTrack solo no alcanza cuando el detector pierde la patente un rato: cuando el auto dobla lejos de la cámara, la
patente reaparece en otro lugar y ByteTrack le da un ID nuevo. Como hay un solo vehículo por escena (Alcance), un ID
nuevo que aparece poco después de que se dejó de ver otro vehículo se toma como el mismo. Se puede apagar con
un_vehiculo_por_escena=False.
"""

from types import SimpleNamespace

import numpy as np

from contratos import Deteccion


class _Cajas:
    """Lo mínimo que ByteTrack necesita de las detecciones: conf, cls, xywh y poder filtrarlas con una máscara."""

    def __init__(self, xywh: np.ndarray, conf: np.ndarray):
        self.xywh = xywh  # centro x, centro y, ancho, alto: la convención de Ultralytics
        self.conf = conf
        self.cls = np.zeros(len(conf), dtype=np.float32)  # una sola clase: patente

    def __len__(self) -> int:
        return len(self.conf)

    def __getitem__(self, mascara) -> "_Cajas":
        return _Cajas(self.xywh[mascara], self.conf[mascara])


class Seguidor:
    """seguidor.actualizar(detecciones) -> [(id, detección), ...] para cada patente que sigue en el cuadro."""

    def __init__(self, cuadros_perdido: int = 45, iou_minimo: float = 0.1, un_vehiculo_por_escena: bool = True):
        from ultralytics.trackers.byte_tracker import BYTETracker

        self.cuadros_perdido = cuadros_perdido
        self.un_vehiculo_por_escena = un_vehiculo_por_escena
        self._reiniciar_ids()

        self.tracker = BYTETracker(SimpleNamespace(
            # Las detecciones ya pasaron el umbral del detector, elegido con validación, así que todas cuentan
            # como seguras: ByteTrack no las vuelve a filtrar por confianza.
            track_high_thresh=0.0,
            track_low_thresh=0.0,
            new_track_thresh=0.0,
            # Cuántos cuadros se espera a una patente que dejó de verse antes de darla por ida.
            track_buffer=cuadros_perdido,
            # Asocia por superposición pura (fuse_score=False) y acepta desde un 10 % de IoU: la patente es chica, y
            # cuando la CPU no llega se saltean cuadros, así que entre dos cuadros procesados se superpone poco.
            match_thresh=1 - iou_minimo,
            fuse_score=False,
        ))

    def actualizar(self, detecciones: list[Deteccion]) -> list[tuple[int, Deteccion]]:
        if detecciones:
            cajas = np.array([d.caja for d in detecciones], dtype=np.float32)
            xywh = np.column_stack([
                (cajas[:, 0] + cajas[:, 2]) / 2, (cajas[:, 1] + cajas[:, 3]) / 2,
                cajas[:, 2] - cajas[:, 0], cajas[:, 3] - cajas[:, 1],
            ])
            conf = np.array([d.confianza for d in detecciones], dtype=np.float32)
        else:
            xywh, conf = np.zeros((0, 4), dtype=np.float32), np.zeros(0, dtype=np.float32)

        # Cada fila es [x1, y1, x2, y2, id, confianza, clase, índice]. Se devuelve la caja del detector (por el
        # índice) y no la que suaviza el tracker: el recorte para el OCR tiene que salir de lo que se ve.
        filas = self.tracker.update(_Cajas(xywh, conf))
        self.cuadro += 1
        conocidos = [fila for fila in filas if int(fila[4]) in self._alias]
        nuevos = [fila for fila in filas if int(fila[4]) not in self._alias]
        en_cuadro = {self._alias[int(fila[4])] for fila in conocidos}
        for fila in nuevos:
            self._alias[int(fila[4])] = self._id_para_nuevo(int(fila[4]), en_cuadro)
            en_cuadro.add(self._alias[int(fila[4])])

        seguidos = []
        for fila in conocidos + nuevos:
            id_ = self._alias[int(fila[4])]
            self._ultimo_visto[id_] = self.cuadro
            seguidos.append((id_, detecciones[int(fila[7])]))
        return seguidos

    def _id_para_nuevo(self, id_bytetrack: int, en_cuadro: set[int]) -> int:
        """El ID de un vehículo que ByteTrack ve por primera vez."""
        if self.un_vehiculo_por_escena:
            # Se dejó de ver hace poco y no está en este cuadro: es el mismo vehículo, que el detector perdió un rato.
            recientes = [id_ for id_, cuadro in self._ultimo_visto.items()
                         if id_ not in en_cuadro and self.cuadro - cuadro <= self.cuadros_perdido]
            if recientes:
                return max(recientes, key=self._ultimo_visto.get)
        return id_bytetrack

    def _reiniciar_ids(self) -> None:
        self.cuadro = 0
        self._alias: dict[int, int] = {}  # ID de ByteTrack -> ID del vehículo
        self._ultimo_visto: dict[int, int] = {}  # ID del vehículo -> último cuadro en que se lo vio

    def reiniciar(self) -> None:
        """Para cuando el video vuelve a empezar: borra los vehículos y los IDs arrancan otra vez en 1."""
        self.tracker.reset()
        self._reiniciar_ids()
