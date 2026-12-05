import numpy as np

from contratos import Decision, Deteccion, Lectura
from estados import MENSAJES, LectorVehiculos, Parametros

CUADRO = np.zeros((480, 640, 3), dtype=np.uint8)
GRANDE = Deteccion(caja=(100, 200, 220, 240), confianza=0.8)  # 120 px de ancho
CHICA = Deteccion(caja=(100, 200, 120, 210), confianza=0.8)  # 20 px de ancho


class OcrFalso:
    def __init__(self, texto="AB123CD", confianza=0.9):
        self.texto, self.confianza, self.llamadas = texto, confianza, 0

    def __call__(self, recorte):
        self.llamadas += 1
        formato = "auto_mercosur" if self.texto else None
        return Lectura(texto_crudo=self.texto or "??", confianza=self.confianza, texto=self.texto, formato=formato)


class ValidadorFalso:
    def __init__(self, autorizadas=("AB123CD",)):
        self.autorizadas, self.lecturas = set(autorizadas), []

    def __call__(self, lectura):
        self.lecturas.append(lectura)
        if lectura.texto is None:
            return Decision("no_confiable", None, lectura.confianza)
        estado = "permitido" if lectura.texto in self.autorizadas else "denegado"
        return Decision(estado, lectura.texto, lectura.confianza)


def armar(ocr=None, validador=None, **parametros):
    cambios = []
    lector = LectorVehiculos(ocr or OcrFalso(), validador or ValidadorFalso(), Parametros(**parametros),
                             lambda v, anterior: cambios.append((v.id, anterior, v.estado, v.mensaje)))
    return lector, cambios


def pasar(lector, deteccion, cuadros, id_=1):
    for _ in range(cuadros):
        visibles = lector.procesar(CUADRO, [(id_, deteccion)] if deteccion else [])
    return visibles


def test_decide_una_vez_y_deja_de_leer():
    ocr, validador = OcrFalso(), ValidadorFalso()
    lector, cambios = armar(ocr, validador, votos_minimos=3)
    [vehiculo] = pasar(lector, GRANDE, 10)
    assert vehiculo.estado == "permitido"
    assert vehiculo.mensaje == MENSAJES["permitido"]
    assert ocr.llamadas == 3  # con la decisión tomada, el OCR no se vuelve a correr
    assert len(validador.lecturas) == 1
    assert cambios == [(1, None, "permitido", MENSAJES["permitido"])]


def test_patente_que_no_esta_en_la_lista():
    lector, _ = armar(validador=ValidadorFalso(autorizadas=()))
    [vehiculo] = pasar(lector, GRANDE, 5)
    assert vehiculo.estado == "denegado"


def test_patente_chica_pide_acercarse_sin_correr_el_ocr():
    ocr = OcrFalso()
    lector, cambios = armar(ocr, ancho_minimo=40)
    [vehiculo] = pasar(lector, CHICA, 6)
    assert (vehiculo.estado, vehiculo.mensaje) == ("reposicionarse", MENSAJES["chica"])
    assert ocr.llamadas == 0
    # Cuando se acerca, empieza a leer y decide.
    [vehiculo] = pasar(lector, GRANDE, 3)
    assert vehiculo.estado == "permitido"
    assert [estado for _, _, estado, _ in cambios] == ["reposicionarse", "leyendo", "permitido"]


def test_sin_decidir_en_n_cuadros_pide_detenerse():
    lector, _ = armar(OcrFalso(texto=None), cuadros_maximos=8)
    [vehiculo] = pasar(lector, GRANDE, 7)
    assert vehiculo.estado == "leyendo"
    [vehiculo] = pasar(lector, GRANDE, 1)
    assert (vehiculo.estado, vehiculo.mensaje) == ("reposicionarse", MENSAJES["sin_decidir"])


def test_se_va_sin_decidir_y_queda_no_confiable():
    validador = ValidadorFalso()
    lector, cambios = armar(OcrFalso(texto=None), validador, cuadros_perdido=3)
    pasar(lector, GRANDE, 6)
    pasar(lector, None, 4)
    assert lector.vehiculos == {}
    assert len(validador.lecturas) == 1 and validador.lecturas[0].texto is None
    assert cambios[-1] == (1, "leyendo", "no_confiable", MENSAJES["no_confiable"])


def test_pocos_cuadros_es_ruido_y_no_se_registra():
    validador = ValidadorFalso()
    lector, cambios = armar(OcrFalso(texto=None), validador, cuadros_minimos=5, cuadros_perdido=3)
    pasar(lector, GRANDE, 4)
    pasar(lector, None, 4)
    assert cambios == [] and validador.lecturas == []


def test_descartar_no_registra_nada():
    validador = ValidadorFalso()
    lector, cambios = armar(OcrFalso(texto=None), validador)
    pasar(lector, GRANDE, 6)
    antes = list(cambios)
    lector.descartar()
    assert lector.vehiculos == {} and cambios == antes and validador.lecturas == []


def test_cerrar_termina_a_todos():
    lector, cambios = armar(OcrFalso(texto=None))
    pasar(lector, GRANDE, 6)
    lector.cerrar()
    assert lector.vehiculos == {}
    assert cambios[-1][2] == "no_confiable"
