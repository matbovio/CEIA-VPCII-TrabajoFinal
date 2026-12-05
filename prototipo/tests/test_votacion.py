import pytest

from contratos import Lectura
from votacion import Votacion


def lectura(texto, confianza=0.9, formato="auto_mercosur"):
    return Lectura(texto_crudo=texto or "?", confianza=confianza, texto=texto, formato=formato if texto else None)


def test_decide_con_los_votos_minimos():
    votacion = Votacion(votos_minimos=3)
    for confianza in (0.9, 0.8):
        votacion.agregar(lectura("AB123CD", confianza))
    assert not votacion.decidida
    votacion.agregar(lectura("AB123CD", 0.7))
    assert votacion.decidida
    ganadora = votacion.ganadora()
    assert ganadora.texto == "AB123CD"
    assert ganadora.formato == "auto_mercosur"
    assert ganadora.confianza == pytest.approx(0.8)


def test_sin_formato_o_con_confianza_baja_no_vota():
    votacion = Votacion(votos_minimos=1, confianza_minima=0.5)
    assert not votacion.agregar(lectura(None))
    assert not votacion.agregar(lectura("AB123CD", confianza=0.4))
    assert not votacion.decidida
    assert votacion.ganadora() is None


def test_un_empate_no_decide():
    votacion = Votacion(votos_minimos=3)
    for _ in range(3):
        votacion.agregar(lectura("AB123CD"))
        votacion.agregar(lectura("AB123CO"))
    assert not votacion.decidida
    votacion.agregar(lectura("AB123CD"))
    assert votacion.decidida
    assert votacion.ganadora().texto == "AB123CD"


def test_lider():
    votacion = Votacion()
    assert votacion.lider() is None
    votacion.agregar(lectura("ABC123", formato="auto_viejo"))
    assert votacion.lider() == ("ABC123", 1)
