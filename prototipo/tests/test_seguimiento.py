from contratos import Deteccion
from seguimiento import Seguidor


def caja(x, y, ancho=60, alto=20, confianza=0.8):
    return Deteccion(caja=(x, y, x + ancho, y + alto), confianza=confianza)


def ids(seguidos):
    return [id_ for id_, _ in seguidos]


def test_la_patente_que_se_mueve_conserva_el_id():
    seguidor = Seguidor()
    vistos = set()
    for paso in range(15):
        vistos.update(ids(seguidor.actualizar([caja(100 + 3 * paso, 200 + 2 * paso)])))
    assert vistos == {1}


def test_devuelve_la_caja_del_detector():
    seguidor = Seguidor()
    deteccion = caja(100, 200)
    assert seguidor.actualizar([deteccion]) == [(1, deteccion)]


def test_una_patente_en_otro_lugar_recibe_otro_id():
    seguidor = Seguidor()
    for paso in range(5):
        seguidor.actualizar([caja(100 + paso, 200)])
    for paso in range(5):
        seguidos = seguidor.actualizar([caja(105 + paso, 200), caja(500, 50)])
    assert sorted(ids(seguidos)) == [1, 2]


def test_un_solo_vehiculo_por_escena_une_un_hueco_del_detector():
    # El detector pierde la patente 10 cuadros y vuelve a verla en otro lugar, como cuando el auto dobla.
    def recorrer(seguidor):
        vistos = []
        for paso in range(5):
            vistos += ids(seguidor.actualizar([caja(100 + paso, 200)]))
        for _ in range(10):
            vistos += ids(seguidor.actualizar([]))
        for paso in range(5):
            vistos += ids(seguidor.actualizar([caja(300 + paso, 400)]))
        return set(vistos)

    assert recorrer(Seguidor(un_vehiculo_por_escena=True)) == {1}
    assert len(recorrer(Seguidor(un_vehiculo_por_escena=False))) == 2


def test_despues_del_hueco_maximo_es_otro_vehiculo():
    seguidor = Seguidor(cuadros_perdido=5)
    for paso in range(5):
        seguidor.actualizar([caja(100 + paso, 200)])
    for _ in range(10):
        seguidor.actualizar([])
    vistos = set()
    for paso in range(5):
        vistos.update(ids(seguidor.actualizar([caja(300 + paso, 400)])))
    assert 1 not in vistos


def test_reiniciar_vuelve_a_empezar_los_ids():
    seguidor = Seguidor()
    for paso in range(5):
        seguidor.actualizar([caja(100 + paso, 200)])
    seguidor.reiniciar()
    assert ids(seguidor.actualizar([caja(400, 100)])) == [1]


def test_sin_detecciones():
    assert Seguidor().actualizar([]) == []
