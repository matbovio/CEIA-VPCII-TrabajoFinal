"""Votación entre los cuadros de un mismo vehículo (tarea PI04).

Un cuadro solo no alcanza: con la patente lejos, movida o con reflejos, el OCR se equivoca en un carácter y la
patente ya no coincide con la lista. Cada cuadro vota su lectura y se decide cuando una junta suficientes votos.
"""

from collections import Counter

from contratos import Formato, Lectura


class Votacion:
    def __init__(self, votos_minimos: int = 3, confianza_minima: float = 0.5):
        self.votos_minimos = votos_minimos
        self.confianza_minima = confianza_minima
        self.votos: Counter[str] = Counter()
        self._confianzas: dict[str, list[float]] = {}
        self._formatos: dict[str, Formato | None] = {}

    def agregar(self, lectura: Lectura) -> bool:
        """Suma la lectura si vale como voto. Devuelve si votó."""
        # Sin formato argentino no vota: no es una patente que el sistema pueda validar (Alcance).
        if lectura.texto is None or lectura.confianza < self.confianza_minima:
            return False
        self.votos[lectura.texto] += 1
        self._confianzas.setdefault(lectura.texto, []).append(lectura.confianza)
        self._formatos[lectura.texto] = lectura.formato
        return True

    def lider(self) -> tuple[str, int] | None:
        """La lectura con más votos hasta ahora y cuántos tiene."""
        return self.votos.most_common(1)[0] if self.votos else None

    @property
    def decidida(self) -> bool:
        """La más votada llega a los votos mínimos y le gana a la segunda: un empate no decide."""
        if not self.votos:
            return False
        (_, primera), *resto = self.votos.most_common(2)
        segunda = resto[0][1] if resto else 0
        return primera >= self.votos_minimos and primera > segunda

    def ganadora(self) -> Lectura | None:
        """La lectura final, como una Lectura más: así se valida con el mismo validate que una foto."""
        if not self.decidida:
            return None
        texto, _ = self.lider()
        confianzas = self._confianzas[texto]
        return Lectura(texto_crudo=texto, confianza=sum(confianzas) / len(confianzas), texto=texto,
                       formato=self._formatos[texto])
