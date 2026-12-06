"""Estado de cada vehículo en el video (tarea PI09).

Cada vehículo, identificado por el seguimiento (PI03), pasa por estos estados:

    leyendo ──────────────► permitido / denegado      la votación (PI04) decidió y validate comparó con la lista
       │  ▲
       ▼  │
    reposicionarse                                    "Acérquese a la cámara": la patente se ve muy chica
                                                      "Detenga el vehículo": pasaron N cuadros sin decidir
    (se va sin decisión) ─► no_confiable              nunca se lo deniega por no poder leerlo (Alcance)

Los tres últimos son finales: una vez decidido el vehículo, no se vuelve a correr el OCR.
"""

from dataclasses import dataclass, field
from typing import Callable, Literal, Optional

import numpy as np

from contratos import Decision, Deteccion, Lectura
from pipeline import recortar
from votacion import Votacion

EstadoVehiculo = Literal["leyendo", "reposicionarse", "permitido", "denegado", "no_confiable"]
FINALES = {"permitido", "denegado", "no_confiable"}

MENSAJES = {
    "leyendo": "Leyendo la patente…",
    "chica": "Acérquese a la cámara",
    "sin_decidir": "Detenga el vehículo",
    "permitido": "Acceso permitido",
    "denegado": "Acceso denegado",
    "no_confiable": "Sin lectura confiable",
}


@dataclass
class Parametros:
    votos_minimos: int = 3  # lecturas iguales para decidir (PI04)
    confianza_minima: float = 0.5  # confianza del OCR para que una lectura vote (PI04)
    ancho_minimo: int = 40  # en píxeles del cuadro: más chica, el OCR lee mal y no se lo corre
    cuadros_maximos: int = 30  # cuadros con OCR sin decidir antes de pedir que se detenga
    cuadros_perdido: int = 45  # cuadros sin ver al vehículo para darlo por ido (el detector lo puede perder ~1 s)
    cuadros_minimos: int = 5  # un vehículo visto en menos cuadros es ruido del detector


@dataclass
class Vehiculo:
    id: int
    votacion: Votacion
    estado: EstadoVehiculo = "leyendo"
    mensaje: str = MENSAJES["leyendo"]
    caja: tuple[int, int, int, int] = (0, 0, 0, 0)
    confianza_detector: float = 0.0
    cuadros: int = 0  # cuadros en los que se lo vio
    cuadros_leidos: int = 0  # cuadros en los que se corrió el OCR
    ultimo_cuadro: int = 0
    confirmado: bool = False  # pasó los cuadros mínimos: desde ahí se avisan sus cambios de estado
    ultima_lectura: Optional[Lectura] = None
    decision: Optional[Decision] = None
    ultimo_recorte: Optional[np.ndarray] = None
    # El mejor recorte de cada lectura que votó, para mostrar en la app el de la ganadora.
    recortes: dict[str, tuple[float, np.ndarray]] = field(default_factory=dict)

    @property
    def final(self) -> bool:
        return self.estado in FINALES

    @property
    def patente(self) -> Optional[str]:
        """La decidida o, mientras se lee, la más votada."""
        if self.decision is not None and self.decision.patente:
            return self.decision.patente
        lider = self.votacion.lider()
        return lider[0] if lider else None

    @property
    def votos(self) -> int:
        lider = self.votacion.lider()
        return lider[1] if lider else 0

    @property
    def recorte(self) -> Optional[np.ndarray]:
        patente = self.patente
        if patente in self.recortes:
            return self.recortes[patente][1]
        return self.ultimo_recorte


class LectorVehiculos:
    """Uno por cámara. lector.procesar(frame, seguidos) -> los vehículos que se ven en el cuadro.

    read_plate y validate se reciben como parámetros, igual que en pipeline.py. al_cambiar(vehiculo, anterior) se
    llama en cada cambio de estado de un vehículo confirmado; anterior es None la primera vez.
    """

    def __init__(
        self,
        read_plate: Callable[[np.ndarray], Lectura],
        validate: Callable[[Lectura], Decision],
        parametros: Optional[Parametros] = None,
        al_cambiar: Optional[Callable[[Vehiculo, Optional[str]], None]] = None,
    ):
        self.read_plate = read_plate
        self.validate = validate
        self.parametros = parametros or Parametros()
        self.al_cambiar = al_cambiar or (lambda vehiculo, anterior: None)
        self.vehiculos: dict[int, Vehiculo] = {}
        self.cuadro = 0

    def procesar(self, frame: np.ndarray, seguidos: list[tuple[int, Deteccion]]) -> list[Vehiculo]:
        self.cuadro += 1
        p = self.parametros
        visibles = []
        for id_, det in seguidos:
            v = self.vehiculos.get(id_)
            if v is None:
                v = self.vehiculos[id_] = Vehiculo(id_, Votacion(p.votos_minimos, p.confianza_minima))
            v.caja, v.confianza_detector = det.caja, det.confianza
            v.cuadros += 1
            v.ultimo_cuadro = self.cuadro
            if not v.final:
                self._leer(frame, v)
            if not v.confirmado and (v.cuadros >= p.cuadros_minimos or v.final):
                v.confirmado = True
                self.al_cambiar(v, None)
            visibles.append(v)
        self._despedir(lambda v: self.cuadro - v.ultimo_cuadro > p.cuadros_perdido)
        return visibles

    def cerrar(self) -> None:
        """Cuando termina el video (o la vuelta del loop): todos los vehículos se van."""
        self._despedir(lambda v: True)

    def descartar(self) -> None:
        """Olvida a todos los vehículos sin registrar nada: para cuando se salta a otro punto del video."""
        self.vehiculos.clear()

    def _leer(self, frame: np.ndarray, v: Vehiculo) -> None:
        p = self.parametros
        x1, _, x2, _ = v.caja
        if x2 - x1 < p.ancho_minimo:
            self._cambiar(v, "reposicionarse", MENSAJES["chica"])
            return

        recorte = recortar(frame, v.caja)
        lectura = self.read_plate(recorte)
        v.ultima_lectura, v.ultimo_recorte = lectura, recorte
        v.cuadros_leidos += 1
        if v.votacion.agregar(lectura):
            anterior = v.recortes.get(lectura.texto)
            if anterior is None or lectura.confianza > anterior[0]:
                v.recortes[lectura.texto] = (lectura.confianza, recorte)

        if v.votacion.decidida:
            v.decision = self.validate(v.votacion.ganadora())
            self._cambiar(v, v.decision.estado, MENSAJES[v.decision.estado])
        elif v.cuadros_leidos >= p.cuadros_maximos:
            self._cambiar(v, "reposicionarse", MENSAJES["sin_decidir"])
        else:
            self._cambiar(v, "leyendo", MENSAJES["leyendo"])

    def _cambiar(self, v: Vehiculo, estado: EstadoVehiculo, mensaje: str) -> None:
        if (v.estado, v.mensaje) == (estado, mensaje):
            return
        anterior = v.estado
        v.estado, v.mensaje = estado, mensaje
        if v.confirmado:
            self.al_cambiar(v, anterior)

    def _despedir(self, se_fue: Callable[[Vehiculo], bool]) -> None:
        for id_, v in list(self.vehiculos.items()):
            if not se_fue(v):
                continue
            del self.vehiculos[id_]
            # El ruido del detector (pocos cuadros) se descarta sin registrar nada. Un vehículo de verdad que se va
            # sin decisión pasa por validate igual, con una lectura sin formato: queda "no_confiable" en el registro.
            if v.confirmado and not v.final:
                cruda = v.ultima_lectura.texto_crudo if v.ultima_lectura else ""
                confianza = v.ultima_lectura.confianza if v.ultima_lectura else 0.0
                v.decision = self.validate(Lectura(texto_crudo=cruda, confianza=confianza))
                self._cambiar(v, "no_confiable", MENSAJES["no_confiable"])
