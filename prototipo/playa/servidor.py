"""El servidor de la app: la página, el login, la API y el WebSocket con el video en vivo.

Usa Starlette y uvicorn, que ya vienen con Streamlit, así que no suma dependencias. Escucha solo en 127.0.0.1: la app
corre local (Alcance) y el login es de demo.

El WebSocket manda al navegador:
  - cada cuadro procesado, en binario: [1 byte: largo del id][id de la cámara][4 bytes: largo de la telemetría]
    [telemetría en JSON][jpeg]. La telemetría trae las cajas de ese cuadro, así se dibujan sobre el cuadro justo;
  - en JSON, el estado de las cámaras cuatro veces por segundo y cada evento apenas pasa.
"""

import asyncio
import base64
import io
import logging
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from PIL import Image, ImageOps
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket

from overlay import COLORES
from playa.almacen import AJUSTES_POR_DEFECTO, CAMPOS_MODELO, Almacen, ErrorDeDatos, miniatura
from playa.camaras import VELOCIDADES, Central, Eventos, base64_jpeg, jpeg

log = logging.getLogger("playa")

WEB = Path(__file__).parent / "web"
COOKIE = "garita_sesion"
# Login de demo: se puede cambiar con variables de entorno, pero no es seguridad real (ver PI07).
USUARIO = os.environ.get("PLAYA_USUARIO", "admin")
CLAVE = os.environ.get("PLAYA_CLAVE", "admin")


def error(mensaje: str, codigo: int = 400) -> JSONResponse:
    return JSONResponse({"error": mensaje}, status_code=codigo)


class Estaticos(StaticFiles):
    """Los archivos de la página (estilos y código). El navegador puede guardarlos, pero antes de usarlos tiene que
    preguntar si cambiaron. Sin esto, Chrome seguía mostrando la versión vieja después de cambiar los archivos."""

    def file_response(self, *args, **kwargs) -> Response:
        respuesta = super().file_response(*args, **kwargs)
        respuesta.headers["Cache-Control"] = "no-cache"
        return respuesta


def pagina_inicial() -> str:
    """index.html con la versión de cada archivo en su dirección (`base.js?v=...`, la hora en que se modificó). Si un
    archivo cambia, cambia su dirección, y el navegador lo pide de nuevo aunque tenga guardado el viejo."""
    html = (WEB / "index.html").read_text(encoding="utf-8")

    def con_version(encontrado: re.Match) -> str:
        archivo = encontrado.group(1)
        return f'/static/{archivo}?v={int((WEB / archivo).stat().st_mtime)}"'

    return re.sub(r'/static/([\w.-]+\.(?:css|js))"', con_version, html)


def crear_app(almacen: Almacen | None = None, crear_modelos=None, con_camaras: bool = True) -> Starlette:
    """Arma la app. Los tests pasan un almacén en una carpeta temporal y modelos falsos."""
    almacen = almacen or Almacen()
    if crear_modelos is None:
        from playa.motor import Modelos as crear_modelos
    app_estado = SimpleNamespace(modelos=None, central=None, eventos=None)
    sesiones: dict[str, str] = {}

    def usuario(conexion) -> str | None:
        return sesiones.get(conexion.cookies.get(COOKIE, ""))

    def con_sesion(funcion):
        async def envuelta(request: Request):
            if usuario(request) is None:
                return error("Tu sesión terminó: volvé a entrar.", 401)
            try:
                return await funcion(request)
            except ErrorDeDatos as e:
                return error(str(e))
        return envuelta

    def camara_o_404(request: Request):
        camara = app_estado.central.camaras.get(request.path_params["id"])
        if camara is None:
            raise ErrorDeDatos("Esa cámara ya no existe.")
        return camara

    # --- Sesión ----------------------------------------------------------------------------------------

    async def entrar(request: Request):
        datos = await request.json()
        ok_usuario = secrets.compare_digest(str(datos.get("usuario", "")).encode(), USUARIO.encode())
        ok_clave = secrets.compare_digest(str(datos.get("clave", "")).encode(), CLAVE.encode())
        if not (ok_usuario and ok_clave):
            return error("El usuario o la clave no coinciden.", 401)
        token = secrets.token_urlsafe(32)
        sesiones[token] = USUARIO
        respuesta = JSONResponse({"usuario": USUARIO})
        respuesta.set_cookie(COOKIE, token, httponly=True, samesite="strict")
        return respuesta

    async def sesion(request: Request):
        nombre = usuario(request)
        return JSONResponse({"usuario": nombre}) if nombre else error("Tu sesión terminó: volvé a entrar.", 401)

    async def salir(request: Request):
        sesiones.pop(request.cookies.get(COOKIE, ""), None)
        respuesta = JSONResponse({"ok": True})
        respuesta.delete_cookie(COOKIE)
        return respuesta

    # --- Estado general y registro (PI10) --------------------------------------------------------------

    def resumen() -> dict:
        registrados = almacen.registrados()
        return {
            "camaras": app_estado.central.estados(),
            "totales": app_estado.eventos.totales(),
            "registrados": {"activos": sum(r["activo"] for r in registrados), "total": len(registrados)},
        }

    @con_sesion
    async def estado(request: Request):
        return JSONResponse({**resumen(), "eventos": app_estado.eventos.recientes(),
                             "opciones": app_estado.modelos.opciones(), "ajustes": app_estado.modelos.ajustes})

    @con_sesion
    async def eventos(request: Request):
        solo_finales = request.query_params.get("finales", "1") == "1"
        limite = min(int(request.query_params.get("limite", 2000)), 20000)
        filas = await run_in_threadpool(almacen.eventos)
        if solo_finales:
            filas = [fila for fila in filas if fila["final"]]
        return JSONResponse(filas[:limite])

    @con_sesion
    async def eventos_csv(request: Request):
        if not almacen.ruta_eventos.exists():
            return error("Todavía no pasó ningún vehículo.", 404)
        return FileResponse(almacen.ruta_eventos, media_type="text/csv", filename="eventos_playa.csv")

    # --- Vehículos autorizados (PI11) ------------------------------------------------------------------

    @con_sesion
    async def registrados(request: Request):
        if request.method == "POST":
            datos = await request.json()
            nuevo = almacen.agregar_registrado(datos.get("patente", ""), datos.get("titular", ""),
                                               datos.get("vehiculo", ""))
            app_estado.modelos.recargar_lista()
            return JSONResponse(nuevo, status_code=201)
        return JSONResponse(almacen.registrados())

    @con_sesion
    async def registrado(request: Request):
        patente = request.path_params["patente"]
        if request.method == "DELETE":
            almacen.borrar_registrado(patente)
            app_estado.modelos.recargar_lista()
            return JSONResponse({"ok": True})
        fila = almacen.actualizar_registrado(patente, await request.json())
        app_estado.modelos.recargar_lista()
        return JSONResponse(fila)

    # --- La carpeta de videos y las cámaras (PI07) -----------------------------------------------------

    @con_sesion
    async def videos(request: Request):
        if request.method == "POST":
            async with request.form(max_files=1, max_fields=5) as formulario:
                archivo = formulario.get("archivo")
                if archivo is None or not hasattr(archivo, "file"):
                    return error("Elegí un video para subir.")
                video = await run_in_threadpool(almacen.guardar_video, archivo.filename, archivo.file)
            return JSONResponse(video, status_code=201)
        return JSONResponse(await run_in_threadpool(almacen.lista_videos))

    @con_sesion
    async def video(request: Request):
        await run_in_threadpool(almacen.borrar_video, request.path_params["archivo"])
        return JSONResponse({"ok": True})

    @con_sesion
    async def video_miniatura(request: Request):
        ruta = almacen.ruta_video(request.path_params["archivo"])
        imagen = await run_in_threadpool(miniatura, ruta)
        if imagen is None:
            return error("No se pudo leer un cuadro de ese video.", 404)
        return Response(imagen, media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})

    @con_sesion
    async def camaras(request: Request):
        if request.method == "POST":
            datos = await request.json()
            camara = almacen.agregar_camara(datos.get("video", ""), datos.get("nombre", ""),
                                            datos.get("tipo", "entrada"))
            await run_in_threadpool(app_estado.central.sincronizar)
            return JSONResponse(camara, status_code=201)
        return JSONResponse(app_estado.central.estados())

    @con_sesion
    async def camara(request: Request):
        id_ = request.path_params["id"]
        if request.method == "DELETE":
            almacen.borrar_camara(id_)
            await run_in_threadpool(app_estado.central.sincronizar)
            return JSONResponse({"ok": True})
        actualizada = almacen.actualizar_camara(id_, await request.json())
        await run_in_threadpool(app_estado.central.sincronizar)
        return JSONResponse(actualizada)

    @con_sesion
    async def control(request: Request):
        """Pausa, reanudar, avanzar o retroceder un cuadro, ir a un cuadro, cambiar la velocidad, o prender y apagar
        la comparación con los otros detectores."""
        camara = camara_o_404(request)
        datos = await request.json()
        accion = datos.get("accion")
        if accion not in ("pausa", "reanudar", "paso", "ir", "velocidad", "comparar"):
            return error(f"No se puede hacer «{accion}» con una cámara.")
        if accion == "velocidad" and datos.get("velocidad") not in VELOCIDADES:
            return error("Las velocidades posibles son 0,25, 0,5, 1 y 2.")
        camara.ordenar(accion, **{k: v for k, v in datos.items() if k != "accion"})
        return JSONResponse({"ok": True})

    @con_sesion
    async def lineas_de_tiempo(request: Request):
        return JSONResponse(camara_o_404(request).lineas_de_tiempo())

    # --- Laboratorio: ajustes generales y prueba con fotos (PI07) --------------------------------------

    @con_sesion
    async def ajustes(request: Request):
        modelos = app_estado.modelos
        if request.method == "PUT":
            datos = await request.json()
            nuevos = almacen.validar_ajustes(datos)
            almacen.guardar_ajustes(nuevos)
            modelos.configurar(nuevos)
            if datos.get("a_todas"):
                for camara in almacen.camaras():
                    almacen.actualizar_camara(camara["id"], {k: nuevos[k] for k in CAMPOS_MODELO})
                await run_in_threadpool(app_estado.central.sincronizar)
        return JSONResponse({"ajustes": modelos.ajustes, "opciones": modelos.opciones(),
                             "por_defecto": AJUSTES_POR_DEFECTO})

    @con_sesion
    async def prueba(request: Request):
        async with request.form(max_files=12, max_fields=10) as formulario:
            recortada = formulario.get("recortada") == "1"
            fotos = [(f.filename, await f.read()) for f in formulario.getlist("fotos") if hasattr(f, "read")]
        if not fotos:
            return error("Elegí al menos una foto.")
        resultados = []
        for nombre, contenido in fotos:
            resultados.append(await run_in_threadpool(probar_foto, nombre, contenido, recortada))
        return JSONResponse(resultados)

    def probar_foto(nombre: str, contenido: bytes, recortada: bool) -> dict:
        try:
            # exif_transpose: las fotos de celular guardan la rotación aparte, en los metadatos.
            imagen = ImageOps.exif_transpose(Image.open(io.BytesIO(contenido))).convert("RGB")
        except Exception:
            return {"nombre": nombre, "error": "No se puede abrir como imagen."}
        frame = cv2.cvtColor(np.array(imagen), cv2.COLOR_RGB2BGR)
        resultado = app_estado.modelos.probar_foto(frame, recortada)
        dibujada = frame.copy()
        grosor = max(2, frame.shape[1] // 400)
        patentes = []
        for det, recorte, lectura, decision in resultado["filas"]:
            x1, y1, x2, y2 = det.caja
            color = COLORES[decision.estado if decision.estado != "no_confiable" else "reposicionarse"]
            cv2.rectangle(dibujada, (x1, y1), (x2, y2), color, grosor)
            patentes.append({
                "recorte": base64_jpeg(recorte),
                "texto_crudo": lectura.texto_crudo,
                "texto": lectura.texto,
                "formato": lectura.formato,
                "confianza_ocr": round(lectura.confianza, 3),
                "confianza_detector": round(det.confianza, 3),
                "ancho": recorte.shape[1],
                "alto": recorte.shape[0],
                "estado": decision.estado,
            })
        return {
            "nombre": nombre,
            "imagen": "data:image/jpeg;base64," + base64.b64encode(jpeg(dibujada, 85, 1280)).decode(),
            "ms_deteccion": round(resultado["ms_deteccion"]),
            "ms_ocr": round(resultado["ms_ocr"]),
            "modelo": resultado["modelo"],
            "recortada": recortada,
            "patentes": patentes,
        }

    # --- WebSocket: video y estado en vivo -------------------------------------------------------------

    async def en_vivo(websocket: WebSocket):
        if usuario(websocket) is None:
            await websocket.close(code=4401)
            return
        await websocket.accept()
        cola = app_estado.eventos.suscribir()
        versiones: dict[str, int] = {}
        ultimo_estado = 0.0
        try:
            await websocket.send_json({"tipo": "estado", **resumen()})
            while True:
                while not cola.empty():
                    await websocket.send_json({"tipo": "evento", "evento": cola.get_nowait()})
                for camara in app_estado.central.lista():
                    version, imagen, telemetria = camara.cuadro
                    if imagen is not None and versiones.get(camara.id) != version:
                        versiones[camara.id] = version
                        id_ = camara.id.encode()
                        await websocket.send_bytes(bytes([len(id_)]) + id_ + len(telemetria).to_bytes(4, "big")
                                                   + telemetria + imagen)
                if time.monotonic() - ultimo_estado > 0.25:
                    ultimo_estado = time.monotonic()
                    await websocket.send_json({"tipo": "estado", **resumen()})
                await asyncio.sleep(1 / 60)
        except Exception:
            pass  # el navegador se fue
        finally:
            app_estado.eventos.desuscribir(cola)

    # --- Arranque ----------------------------------------------------------------------------------------

    async def inicio(request: Request):
        return HTMLResponse(pagina_inicial(), headers={"Cache-Control": "no-store"})

    @asynccontextmanager
    async def ciclo(app):
        app_estado.modelos = await run_in_threadpool(crear_modelos, almacen)
        app_estado.eventos = Eventos(almacen)
        app_estado.central = Central(almacen, app_estado.modelos, app_estado.eventos.publicar)
        if con_camaras:
            await run_in_threadpool(app_estado.central.sincronizar)
        yield
        await run_in_threadpool(app_estado.central.detener_todas)

    rutas = [
        Route("/", inicio),
        Route("/api/sesion", entrar, methods=["POST"]),
        Route("/api/sesion", sesion, methods=["GET"]),
        Route("/api/sesion", salir, methods=["DELETE"]),
        Route("/api/estado", estado),
        Route("/api/eventos", eventos),
        Route("/api/eventos.csv", eventos_csv),
        Route("/api/registrados", registrados, methods=["GET", "POST"]),
        Route("/api/registrados/{patente}", registrado, methods=["PATCH", "DELETE"]),
        Route("/api/videos", videos, methods=["GET", "POST"]),
        Route("/api/videos/{archivo}", video, methods=["DELETE"]),
        Route("/api/videos/{archivo}/miniatura.jpg", video_miniatura),
        Route("/api/camaras", camaras, methods=["GET", "POST"]),
        Route("/api/camaras/{id}", camara, methods=["PATCH", "DELETE"]),
        Route("/api/camaras/{id}/control", control, methods=["POST"]),
        Route("/api/camaras/{id}/lineas", lineas_de_tiempo),
        Route("/api/ajustes", ajustes, methods=["GET", "PUT"]),
        Route("/api/prueba", prueba, methods=["POST"]),
        WebSocketRoute("/ws", en_vivo),
        Mount("/static", Estaticos(directory=WEB), name="static"),
    ]
    return Starlette(routes=rutas, lifespan=ciclo)
