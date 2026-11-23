"""Lista de autorizados y decisión de acceso (tarea PI01).

La lista es un CSV con una columna `patente`. Cada decisión se agrega a un CSV de
registro con la hora, la patente, la confianza y el estado.
"""

import csv
from datetime import datetime
from pathlib import Path

from contratos import Decision, Lectura


class Validador:
    """Se usa como función: validador(lectura) -> Decision, que es la firma de validate."""

    def __init__(self, ruta_lista: Path, ruta_registro: Path):
        self.ruta_lista = Path(ruta_lista)
        self.ruta_registro = Path(ruta_registro)
        self.autorizadas = self._leer_lista()

    def _leer_lista(self) -> set[str]:
        if not self.ruta_lista.exists():
            return set()
        with open(self.ruta_lista, newline="") as f:
            return {fila["patente"].strip().upper() for fila in csv.DictReader(f)}

    def _guardar_lista(self) -> None:
        self.ruta_lista.parent.mkdir(parents=True, exist_ok=True)
        with open(self.ruta_lista, "w", newline="") as f:
            escritor = csv.writer(f)
            escritor.writerow(["patente"])
            for patente in sorted(self.autorizadas):
                escritor.writerow([patente])

    def agregar(self, patente: str) -> None:
        self.autorizadas.add(patente.strip().upper())
        self._guardar_lista()

    def sacar(self, patente: str) -> None:
        self.autorizadas.discard(patente.strip().upper())
        self._guardar_lista()

    def _registrar(self, decision: Decision) -> None:
        nuevo = not self.ruta_registro.exists()
        self.ruta_registro.parent.mkdir(parents=True, exist_ok=True)
        with open(self.ruta_registro, "a", newline="") as f:
            escritor = csv.writer(f)
            if nuevo:
                escritor.writerow(["fecha_hora", "patente", "confianza", "estado"])
            escritor.writerow([
                datetime.now().isoformat(timespec="seconds"),
                decision.patente or "",
                f"{decision.confianza:.3f}",
                decision.estado,
            ])

    def __call__(self, lectura: Lectura) -> Decision:
        if lectura.texto is None:
            # Nunca se deniega por una lectura sin formato: se pide reposicionarse (ver Alcance).
            decision = Decision(estado="no_confiable", patente=None, confianza=lectura.confianza)
        elif lectura.texto in self.autorizadas:
            decision = Decision(estado="permitido", patente=lectura.texto, confianza=lectura.confianza)
        else:
            decision = Decision(estado="denegado", patente=lectura.texto, confianza=lectura.confianza)
        self._registrar(decision)
        return decision
