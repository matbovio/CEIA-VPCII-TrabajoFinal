"""Tests de la app de la playa (PI07, PI10 y PI11), con modelos falsos: no cargan detectores ni OCR reales."""

import json
import re
import threading
import time
import warnings

import cv2
import numpy as np
import pytest

warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient`")
from starlette.testclient import TestClient  # noqa: E402

import falsos  # noqa: E402
from contratos import Deteccion  # noqa: E402
from estados import Parametros  # noqa: E402
from playa.almacen import AJUSTES_POR_DEFECTO, Almacen, ErrorDeDatos  # noqa: E402
from playa.servidor import crear_app  # noqa: E402
from validacion import Validador  # noqa: E402


class ModelosFalsos:
    """Lo que la app usa de playa.motor.Modelos, con las piezas falsas de falsos.py.

    El detector falso devuelve la patente de siempre y, además, una caja con confianza 0,2: por debajo del umbral.
    """

    def __init__(self, almacen):
        self.almacen = almacen
        self.ajustes = dict(AJUSTES_POR_DEFECTO)
        # El detector falso marca una patente chica: sin ancho mínimo, para que se lea.
        self.parametros = Parametros(ancho_minimo=0)
        self.recargar_lista()

    def recargar_lista(self):
        self.validador = Validador(self.almacen.ruta_autorizadas, self.almacen.ruta_registro)
        self.titulares = self.almacen.titulares()

    def configurar(self, ajustes):
        self.ajustes = ajustes

    @staticmethod
    def detector_usable(clave):
        return clave

    def umbral(self, config):
        return config["umbral"] if config.get("umbral") is not None else 0.4

    def detectar(self, clave, frame):
        return falsos.detect(frame) + [Deteccion(caja=(0, 0, 10, 5), confianza=0.2)], 1.0

    def leer(self, clave, modelo_fast, recorte):
        return falsos.read_plate(recorte)

    def validar(self, lectura):
        return self.validador(lectura)

    def descripcion(self, config):
        return {"detector": config["detector"], "nombre_detector": "falso", "umbral": self.umbral(config),
                "umbral_validacion": 0.4, "ocr": config["ocr"], "nombre_ocr": "falso", "modelo_fast": None}

    @staticmethod
    def opciones():
        return {"detectores": [], "ocrs": [], "modelos_fast": [], "piso": 0.1}

    @staticmethod
    def disponibles():
        return ["yolo26", "otro"]

    @staticmethod
    def umbral_de_validacion(clave):
        return 0.4


@pytest.fixture
def almacen(tmp_path):
    ejemplo = tmp_path / "autorizadas_ejemplo.csv"
    ejemplo.write_text("patente\nABC123\n")
    return Almacen(tmp_path / "locales", tmp_path / "salidas", tmp_path / "videos", ejemplo)


@pytest.fixture
def cliente(almacen):
    with TestClient(crear_app(almacen, crear_modelos=ModelosFalsos, con_camaras=False)) as cliente:
        yield cliente


def entrar(cliente):
    assert cliente.post("/api/sesion", json={"usuario": "admin", "clave": "admin"}).status_code == 200


def video_de_prueba(ruta, cuadros=20):
    escritor = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 120))
    for i in range(cuadros):
        escritor.write(np.full((120, 160, 3), (i * 10) % 256, dtype=np.uint8))
    escritor.release()


def esperar(condicion, segundos=5.0):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if condicion():
            return True
        time.sleep(0.05)
    return False


# --- Sesión -----------------------------------------------------------------------------------------

def test_sin_sesion_la_api_responde_401(cliente):
    assert cliente.get("/api/estado").status_code == 401
    assert cliente.get("/api/registrados").status_code == 401
    assert cliente.get("/api/videos").status_code == 401
    assert cliente.post("/api/sesion", json={"usuario": "admin", "clave": "otra"}).status_code == 401


def test_la_pagina_no_queda_vieja_en_el_navegador(cliente):
    """La página pide cada archivo con su versión, y el navegador tiene que preguntar antes de usar uno guardado."""
    pagina = cliente.get("/")
    assert pagina.headers["cache-control"] == "no-store"
    assert re.search(r'/static/base\.js\?v=\d+"', pagina.text)
    assert re.search(r'/static/estilos\.css\?v=\d+"', pagina.text)
    archivo = cliente.get("/static/base.js")
    assert archivo.status_code == 200
    assert archivo.headers["cache-control"] == "no-cache"


def test_con_admin_admin_entra_y_sale(cliente):
    entrar(cliente)
    assert cliente.get("/api/sesion").json() == {"usuario": "admin"}
    assert cliente.get("/api/estado").status_code == 200
    cliente.delete("/api/sesion")
    assert cliente.get("/api/estado").status_code == 401


# --- Vehículos autorizados (PI11) -------------------------------------------------------------------

def test_la_lista_arranca_con_las_patentes_de_ejemplo(almacen):
    assert [r["patente"] for r in almacen.registrados()] == ["ABC123"]
    assert almacen.ruta_autorizadas.read_text().split() == ["patente", "ABC123"]


def test_una_patente_sin_formato_no_se_carga(cliente):
    entrar(cliente)
    respuesta = cliente.post("/api/registrados", json={"patente": "AB12", "titular": "Ana"})
    assert respuesta.status_code == 400
    assert "no es una patente argentina" in respuesta.json()["error"]
    assert cliente.post("/api/registrados", json={"patente": "ab 123 cd", "titular": ""}).status_code == 400


def test_agregar_suspender_editar_y_sacar(cliente, almacen):
    entrar(cliente)
    respuesta = cliente.post("/api/registrados", json={"patente": "ab-123-cd", "titular": "Ana Gómez"})
    assert respuesta.status_code == 201 and respuesta.json()["patente"] == "AB123CD"
    lectura = falsos.read_plate(None)  # siempre lee AB123CD
    assert Validador(almacen.ruta_autorizadas, almacen.ruta_registro)(lectura).estado == "permitido"

    cliente.patch("/api/registrados/AB123CD", json={"activo": False, "titular": "Ana B. Gómez"})
    assert Validador(almacen.ruta_autorizadas, almacen.ruta_registro)(lectura).estado == "denegado"
    assert almacen.titulares()["AB123CD"] == {"titular": "Ana B. Gómez", "activo": False}

    assert cliente.delete("/api/registrados/AB123CD").status_code == 200
    assert "AB123CD" not in almacen.titulares()


def test_no_se_repite_una_patente(almacen):
    almacen.agregar_registrado("AB123CD", "Ana")
    with pytest.raises(ErrorDeDatos):
        almacen.agregar_registrado("AB 123 CD", "Otra persona")


# --- Carpeta de videos y cámaras (PI07) -------------------------------------------------------------

def subir(cliente, ruta):
    with open(ruta, "rb") as f:
        return cliente.post("/api/videos", files={"archivo": (ruta.name, f, "video/mp4")})


def test_el_video_subido_va_a_la_carpeta_y_la_camara_lo_usa(cliente, almacen, tmp_path):
    entrar(cliente)
    ruta = tmp_path / "entrada norte.mp4"
    video_de_prueba(ruta)
    respuesta = subir(cliente, ruta)
    assert respuesta.status_code == 201
    video = respuesta.json()["archivo"]
    assert (almacen.videos / video).exists()

    camara = cliente.post("/api/camaras", json={"video": video, "nombre": "Portón 1", "tipo": "salida"}).json()
    assert (camara["nombre"], camara["tipo"], camara["detector"]) == ("Portón 1", "salida", "yolo26")
    assert cliente.get("/api/videos").json()[0]["camaras"] == ["Portón 1"]

    # Con una cámara que lo usa, el video no se puede borrar.
    assert cliente.delete(f"/api/videos/{video}").status_code == 400
    # Quitar la cámara deja el video en la carpeta.
    assert cliente.delete(f"/api/camaras/{camara['id']}").status_code == 200
    assert almacen.camaras() == [] and (almacen.videos / video).exists()
    assert cliente.delete(f"/api/videos/{video}").status_code == 200
    assert not (almacen.videos / video).exists()


def test_cada_camara_elige_su_modelo(cliente, almacen, tmp_path):
    entrar(cliente)
    video_de_prueba(tmp_path / "v.mp4")
    video = subir(cliente, tmp_path / "v.mp4").json()["archivo"]
    camara = cliente.post("/api/camaras", json={"video": video}).json()
    ruta = f"/api/camaras/{camara['id']}"
    assert cliente.patch(ruta, json={"detector": "faster_rcnn", "umbral": 0.7}).status_code == 200
    assert (almacen.camara(camara["id"])["detector"], almacen.camara(camara["id"])["umbral"]) == ("faster_rcnn", 0.7)
    assert cliente.patch(ruta, json={"umbral": 1.5}).status_code == 400
    assert cliente.patch(ruta, json={"detector": "inventado"}).status_code == 400
    assert cliente.patch(ruta, json={"tipo": "costado"}).status_code == 400


def test_la_camara_nueva_va_al_final(almacen, tmp_path):
    video_de_prueba(tmp_path / "v.mp4")
    with open(tmp_path / "v.mp4", "rb") as f:
        video = almacen.guardar_video("v.mp4", f)["archivo"]
    for nombre in ("primera", "segunda", "tercera"):
        almacen.agregar_camara(video, nombre)
    assert [c["nombre"] for c in almacen.camaras()] == ["primera", "segunda", "tercera"]


def test_un_archivo_que_no_es_video_no_se_sube(cliente):
    entrar(cliente)
    assert cliente.post("/api/videos", files={"archivo": ("notas.txt", b"hola", "text/plain")}).status_code == 400


def test_no_se_sale_de_la_carpeta_de_videos(cliente):
    entrar(cliente)
    assert cliente.post("/api/camaras", json={"video": "../locales/camaras.json"}).status_code == 400


def test_los_videos_de_la_primera_version_se_mudan(tmp_path):
    vieja = tmp_path / "locales" / "videos"
    vieja.mkdir(parents=True)
    video_de_prueba(vieja / "viejo.mp4")
    almacen = Almacen(tmp_path / "locales", tmp_path / "salidas", tmp_path / "videos", tmp_path / "no.csv")
    assert (almacen.videos / "viejo.mp4").exists() and not vieja.exists()


def test_ajustes_fuera_de_rango_no_se_guardan(cliente):
    entrar(cliente)
    assert cliente.put("/api/ajustes", json={"votos_minimos": 0}).status_code == 400
    assert cliente.put("/api/ajustes", json={"detector": "inventado"}).status_code == 400
    respuesta = cliente.put("/api/ajustes", json={"votos_minimos": 5})
    assert respuesta.status_code == 200 and respuesta.json()["ajustes"]["votos_minimos"] == 5


# --- La cámara en marcha ----------------------------------------------------------------------------

@pytest.fixture
def con_camara(almacen):
    video_de_prueba(almacen.videos / "camara.mp4", cuadros=30)
    almacen.agregar_camara("camara.mp4", "Portón")
    with TestClient(crear_app(almacen, crear_modelos=ModelosFalsos)) as cliente:
        entrar(cliente)
        [camara] = cliente.get("/api/camaras").json()
        yield cliente, camara["id"]


def test_la_camara_procesa_el_video_y_publica_eventos(con_camara, almacen):
    # Con el detector falso siempre hay una patente: el vehículo se decide y el evento llega al registro.
    cliente, _ = con_camara
    assert esperar(lambda: any(e["final"] for e in almacen.eventos()))
    eventos = cliente.get("/api/eventos").json()
    assert eventos[0]["estado"] == "denegado" and eventos[0]["patente"] == "AB123CD"


def test_el_websocket_manda_el_cuadro_con_su_telemetria(con_camara):
    cliente, id_ = con_camara
    with cliente.websocket_connect("/ws") as ws:
        assert ws.receive_json()["tipo"] == "estado"
        for _ in range(50):
            mensaje = ws.receive()
            if mensaje.get("bytes"):
                break
        datos = mensaje["bytes"]
        largo = datos[0]
        assert datos[1:1 + largo].decode() == id_
        largo_json = int.from_bytes(datos[1 + largo:5 + largo], "big")
        telemetria = json.loads(datos[5 + largo:5 + largo + largo_json])
        assert datos[5 + largo + largo_json:][:2] == b"\xff\xd8"  # empieza el JPEG
    # La caja de 0,2 llega marcada como descartada: está por debajo del umbral de 0,4.
    confianzas = {caja[4]: caja[5] for caja in telemetria["d"]}
    assert confianzas == {0.9: True, 0.2: False}


def test_pausa_paso_ir_y_velocidad(con_camara):
    cliente, id_ = con_camara
    ruta = f"/api/camaras/{id_}/control"
    estado = lambda: next(c for c in cliente.get("/api/camaras").json() if c["id"] == id_)  # noqa: E731

    assert cliente.post(ruta, json={"accion": "pausa"}).status_code == 200
    assert esperar(lambda: estado()["pausado"])
    cliente.post(ruta, json={"accion": "ir", "cuadro": 10})
    assert esperar(lambda: estado()["cuadro"] == 10)
    cliente.post(ruta, json={"accion": "paso", "cuadros": 1})
    assert esperar(lambda: estado()["cuadro"] == 11)
    cliente.post(ruta, json={"accion": "paso", "cuadros": -1})
    assert esperar(lambda: estado()["cuadro"] == 10)
    time.sleep(0.3)
    assert estado()["cuadro"] == 10  # en pausa no avanza

    assert cliente.post(ruta, json={"accion": "velocidad", "velocidad": 3}).status_code == 400
    cliente.post(ruta, json={"accion": "velocidad", "velocidad": 0.5})
    cliente.post(ruta, json={"accion": "reanudar"})
    assert esperar(lambda: estado()["cuadro"] > 10 and not estado()["pausado"])
    assert estado()["velocidad"] == 0.5
    assert cliente.post(ruta, json={"accion": "saltar"}).status_code == 400


def test_lineas_de_tiempo_y_comparar_en_vivo(con_camara):
    cliente, id_ = con_camara
    lineas = lambda: cliente.get(f"/api/camaras/{id_}/lineas").json()  # noqa: E731
    assert esperar(lambda: any(v is not None for v in lineas()["trazas"].get("yolo26", [None])))
    assert lineas()["total"] == 30 and max(v for v in lineas()["trazas"]["yolo26"] if v is not None) == 0.9
    assert "otro" not in lineas()["trazas"]  # sin comparar, solo corre el detector de la cámara

    # Con la comparación prendida, cada cuadro pasa también por los otros detectores, sin pausar.
    assert cliente.post(f"/api/camaras/{id_}/control", json={"accion": "comparar", "activo": True}).status_code == 200
    assert esperar(lambda: "otro" in lineas()["trazas"])
    with cliente.websocket_connect("/ws") as ws:
        for _ in range(80):
            mensaje = ws.receive()
            datos = mensaje.get("bytes")
            if not datos:
                continue
            largo = datos[0]
            largo_json = int.from_bytes(datos[1 + largo:5 + largo], "big")
            telemetria = json.loads(datos[5 + largo:5 + largo + largo_json])
            if "x" in telemetria:
                break
    assert telemetria["x"]["otro"]["u"] == 0.4 and telemetria["x"]["otro"]["d"][0][4] == 0.9
    camara = next(c for c in cliente.get("/api/camaras").json() if c["id"] == id_)
    assert camara["comparando"] and not camara["pausado"]
