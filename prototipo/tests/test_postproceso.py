import pytest

from postproceso import formato_exacto, normalizar


def test_formato_exacto_no_corrige():
    assert formato_exacto("ab 123 cd") == "auto_mercosur"
    assert formato_exacto("A123BCD") == "moto_mercosur"
    assert formato_exacto("A8C123") is None  # al OCR se le corregiría; a una persona no
    assert formato_exacto("HOLA") is None


@pytest.mark.parametrize("crudo, esperado, formato", [
    # Lecturas limpias de los cuatro formatos
    ("ABC123", "ABC123", "auto_viejo"),
    ("AB123CD", "AB123CD", "auto_mercosur"),
    ("123ABC", "123ABC", "moto_vieja"),
    ("A123BCD", "A123BCD", "moto_mercosur"),
    # Espacios, guiones, minúsculas y el texto impreso en la chapa
    ("ab 123 cd", "AB123CD", "auto_mercosur"),
    ("ABC-123", "ABC123", "auto_viejo"),
    ("REPUBLICA ARGENTINA AB 123 CD", "AB123CD", "auto_mercosur"),
    # Confusiones corregidas según la posición
    ("A8C123", "ABC123", "auto_viejo"),  # 8 donde va letra -> B
    ("ABC1Z3", "ABC123", "auto_viejo"),  # Z donde va dígito -> 2
    ("AB1O3CD", "AB103CD", "auto_mercosur"),  # O donde va dígito -> 0
    ("0B123CD", "OB123CD", "auto_mercosur"),  # 0 donde va letra -> O
])
def test_lecturas_validas(crudo, esperado, formato):
    assert normalizar(crudo) == (esperado, formato)


@pytest.mark.parametrize("crudo", [
    "",
    "AB123",  # le faltan caracteres
    "AB1234CD",  # le sobra uno
    "ABC12#",  # el símbolo se borra y queda corto
    "ABCDEF",  # puras letras: haría falta corregir 3, más que el máximo
    "AB123C?",  # le falta un carácter
])
def test_lecturas_no_confiables(crudo):
    assert normalizar(crudo) == (None, None)


def test_empate_entre_formatos_es_no_confiable():
    # Auto Mercosur (LLDDDLL) y moto Mercosur (LDDDLLL) difieren en las posiciones 1 y 4.
    # "AB12BCD" encaja como auto "AB128CD" (B->8 en la 4) y como moto "A812BCD" (B->8 en la 1):
    # una corrección cada uno, así que no hay forma de saber cuál es.
    assert normalizar("AB12BCD") == (None, None)
    # Lo mismo con "AB12OCD": auto "AB120CD" (O->0 en la 4) contra moto "A812OCD" (B->8 en la 1).
    assert normalizar("AB12OCD") == (None, None)


def test_gana_el_formato_con_menos_correcciones():
    # Como auto viejo hacen falta 2 correcciones (8->B, B->8); como moto vieja, 4.
    assert normalizar("B8B8B8") == ("BBB888", "auto_viejo")
