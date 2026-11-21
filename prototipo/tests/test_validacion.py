import csv

from contratos import Lectura
from validacion import Validador


def crear(tmp_path, patentes=("AB123CD",)):
    lista = tmp_path / "autorizadas.csv"
    lista.write_text("patente\n" + "\n".join(patentes) + "\n")
    return Validador(lista, tmp_path / "registro.csv")


def test_permitido_y_denegado(tmp_path):
    validar = crear(tmp_path)
    assert validar(Lectura("AB 123 CD", 0.9, "AB123CD", "auto_mercosur")).estado == "permitido"
    assert validar(Lectura("AC 456 DE", 0.9, "AC456DE", "auto_mercosur")).estado == "denegado"


def test_sin_formato_es_no_confiable_y_no_denegado(tmp_path):
    validar = crear(tmp_path)
    decision = validar(Lectura("A?12", 0.4))
    assert decision.estado == "no_confiable"
    assert decision.patente is None


def test_coincidencia_exacta(tmp_path):
    # Una patente que difiere en un solo carácter no pasa.
    validar = crear(tmp_path)
    assert validar(Lectura("AB123CE", 0.9, "AB123CE", "auto_mercosur")).estado == "denegado"


def test_registro(tmp_path):
    validar = crear(tmp_path)
    validar(Lectura("AB123CD", 0.95, "AB123CD", "auto_mercosur"))
    validar(Lectura("??", 0.2))
    with open(tmp_path / "registro.csv") as f:
        filas = list(csv.DictReader(f))
    assert [f["estado"] for f in filas] == ["permitido", "no_confiable"]
    assert filas[0]["patente"] == "AB123CD" and filas[0]["confianza"] == "0.950"


def test_agregar_y_sacar_persisten(tmp_path):
    validar = crear(tmp_path, patentes=())
    validar.agregar("ac456de")
    assert "AC456DE" in Validador(validar.ruta_lista, validar.ruta_registro).autorizadas
    validar.sacar("AC456DE")
    assert Validador(validar.ruta_lista, validar.ruta_registro).autorizadas == set()
