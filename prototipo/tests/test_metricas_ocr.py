import pytest

from metricas_ocr import cer, distancia


def test_iguales_dan_cero():
    assert distancia("AB123CD", "AB123CD") == 0
    assert cer("AB123CD", "AB123CD") == 0


def test_un_caracter_cambiado():
    assert distancia("AB123C0", "AB123CD") == 1
    assert cer("AB123C0", "AB123CD") == pytest.approx(1 / 7)


def test_caracter_de_mas_y_de_menos():
    assert distancia("ABC1234", "ABC123") == 1  # sobra uno
    assert distancia("ABC12", "ABC123") == 1  # falta uno


def test_lectura_vacia_es_todo_error():
    assert distancia("", "ABC123") == 6
    assert cer("", "ABC123") == 1


def test_puede_pasar_de_uno():
    assert cer("XXXXXXXXXXXX", "ABC123") == 2


def test_texto_real_vacio_no_se_acepta():
    with pytest.raises(ValueError):
        cer("ABC", "")
