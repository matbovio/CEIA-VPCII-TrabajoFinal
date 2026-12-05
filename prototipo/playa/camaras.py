"""Las cámaras simuladas y los eventos que publican.

Cada cámara reproduce un video de la carpeta videos/ en loop, como si fuera en vivo:
  - a velocidad real (o más lenta, para mirar la detección con calma), procesando el cuadro que corresponde a la
    hora; si el procesamiento no llega, los cuadros del medio se saltean, igual que en una cámara en vivo;
  - se puede pausar, avanzar o retroceder de a un cuadro e ir a cualquier punto del video;
  - en pausa, si se cambia el modelo o el umbral, el mismo cuadro se vuelve a analizar.

Por cada cuadro procesado publica el JPEG limpio y la telemetría del cuadro: las cajas con su confianza, lo que leyó
el OCR y el estado del vehículo. Las cajas las dibuja el navegador, así el zoom las mantiene nítidas.
"""

import asyncio
import base64
import json
import logging
import queue
import threading
import time
from collections import deque
from datetime import date

import cv2
import numpy as np

from contratos import Lectura
from estados import LectorVehiculos, Vehiculo
from overlay import principal
from playa.almacen import ahora, info_video
from pipeline import recortar
from postproceso import formato_exacto
from seguimiento import Seguidor

log = logging.getLogger("playa")

LADO_MAXIMO = 1280  # el video se achica a este lado mayor para mandarlo al navegador
VELOCIDADES = (0.25, 0.5, 1.0, 2.0)
# Un código por estado para la cinta de la línea de tiempo (0: sin vehículo).
CODIGOS = {"leyendo": 1, "reposicionarse": 2, "permitido": 3, "denegado": 4, "no_confiable": 5}


def jpeg(imagen: np.ndarray, calidad: int = 80, lado_maximo: int | None = None) -> bytes:
    if lado_maximo:
        alto, ancho = imagen.shape[:2]
        escala = lado_maximo / max(alto, ancho)
        if escala < 1:
            imagen = cv2.resize(imagen, (round(ancho * escala), round(alto * escala)), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", imagen, [cv2.IMWRITE_JPEG_QUALITY, calidad])[1].tobytes()


def base64_jpeg(imagen: np.ndarray | None, lado_maximo: int = 320) -> str | None:
    if imagen is None or imagen.size == 0:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(jpeg(imagen, 90, lado_maximo)).decode()


class Camara:
    def __init__(self, config: dict, ruta, modelos, al_evento):
        self.config = dict(config)
        self.id = config["id"]
        self.ruta = ruta
        self.modelos = modelos
        self.al_evento = al_evento
        self.info = info_video(ruta)
        self.total = max(self.info["cuadros"], 1)
        self.fps_video = self.info["fps"] or 30.0
        # Lo que se manda al navegador: (versión, jpeg, telemetría). Se reemplaza entero, nunca se edita.
        self.cuadro: tuple[int, bytes | None, bytes | None] = (0, None, None)
        self.fps = 0.0
        self.vuelta = 1
        self.indice = -1  # el último cuadro leído del video
        self.pausado = False
        self.velocidad = 1.0
        # Comparar: además del detector de la cámara, cada cuadro pasa por los otros detectores disponibles. Es solo
        # para mirar: el seguimiento y la decisión siguen usando el de la cámara.
        self.comparando = False
        self.error: str | None = None
        # Para la línea de tiempo: la mejor confianza de cada cuadro, por detector, y el estado en esta vuelta.
        self.trazas: dict[str, list[float | None]] = {}
        self.cinta: list[int] = [0] * self.total
        self.votos_cuadro: dict[int, str] = {}  # cuadro -> lectura que votó, en esta vuelta
        self._ultima_final: tuple[dict, float] | None = None
        self._permitido_hasta = 0.0
        self._lectura_cuadro: tuple | None = None
        self._frame: np.ndarray | None = None
        self._comandos: queue.Queue = queue.Queue()
        self.estado = self._resumen_libre()
        self._detener = threading.Event()
        self._hilo = threading.Thread(target=self._correr, daemon=True, name=f"camara-{self.id}")

    def iniciar(self) -> None:
        self._hilo.start()

    def detener(self) -> None:
        self._detener.set()
        self._comandos.put(("nada", {}))
        self._hilo.join(timeout=5)

    def actualizar_config(self, config: dict) -> None:
        modelo_antes = {k: self.config.get(k) for k in ("detector", "umbral", "ocr", "modelo_fast")}
        self.config = dict(config)
        if modelo_antes != {k: config.get(k) for k in modelo_antes}:
            self._comandos.put(("reanalizar", {}))  # en pausa, se ve el cambio sobre el mismo cuadro

    def ordenar(self, accion: str, **datos) -> None:
        """pausa, reanudar, paso (+1 o -1), ir (a un cuadro), velocidad o comparar (activo: sí o no)."""
        self._comandos.put((accion, datos))

    # --- El loop de la cámara ------------------------------------------------------------------------

    def _correr(self) -> None:
        try:
            self._loop()
        except Exception as error:  # que una cámara rota no tire abajo la app
            log.exception("La cámara %s se detuvo", self.config["nombre"])
            self.error = f"La cámara se detuvo: {error}"
            self._publicar_estado([])

    def _abrir(self) -> None:
        self._captura = cv2.VideoCapture(str(self.ruta))
        if not self._captura.isOpened():
            raise RuntimeError("OpenCV no pudo abrir el video")

    def _loop(self) -> None:
        self._abrir()
        self._seguidor = Seguidor(self.modelos.parametros.cuadros_perdido)
        self._lector = LectorVehiculos(self._leer, self.modelos.validar, self.modelos.parametros, self._al_cambiar)
        self._rebase()
        self._ultimo_procesado = None

        while not self._detener.is_set():
            self._atender_comandos(espera=0.2 if self.pausado else 0)
            if self._detener.is_set():
                break
            if self.pausado:
                self._publicar_estado(self._en_escena())  # para que la barrera se cierre a su hora
                continue
            objetivo = int((time.monotonic() - self._inicio) * self.fps_video * self.velocidad)
            if objetivo <= self.indice:
                # Va adelantado: espera la hora del cuadro siguiente (o una orden).
                falta = self._inicio + (self.indice + 1) / (self.fps_video * self.velocidad) - time.monotonic()
                self._atender_comandos(espera=max(0.0, min(falta, 0.2)))
                continue
            ok = True
            while ok and self.indice < objetivo - 1:  # saltea los cuadros que no llegó a procesar
                ok = self._captura.grab()
                self.indice += 1
            frame = self._siguiente() if ok else None
            if frame is None:
                self._nueva_vuelta()
                continue
            self._procesar(frame)
        self._captura.release()

    def _siguiente(self) -> np.ndarray | None:
        ok, frame = self._captura.read()
        if not ok:
            return None
        self.indice += 1
        return frame

    def _rebase(self) -> None:
        """La hora a la que corresponde el cuadro 0, para seguir desde el cuadro actual a la velocidad actual."""
        self._inicio = time.monotonic() - (self.indice + 1) / (self.fps_video * self.velocidad)

    def _nueva_vuelta(self) -> None:
        """Terminó el video: los vehículos se van y arranca de nuevo, como si llegara otro auto."""
        self._lector.cerrar()
        self._seguidor.reiniciar()
        self._captura.release()
        self._abrir()
        self.indice = -1
        self.vuelta += 1
        self.cinta = [0] * self.total
        self.votos_cuadro = {}
        self._ultimo_procesado = None
        self._rebase()

    def _ir(self, cuadro: int) -> None:
        """Salta a un cuadro. El seguimiento empieza de cero, sin registrar a los vehículos que había."""
        cuadro = max(0, min(int(cuadro), self.total - 1))
        self._lector.descartar()
        self._seguidor.reiniciar()
        self._captura.set(cv2.CAP_PROP_POS_FRAMES, cuadro)
        self.indice = cuadro - 1
        frame = self._siguiente()
        if frame is not None:
            self._procesar(frame)
        self._ultimo_procesado = None
        self._rebase()

    def _atender_comandos(self, espera: float) -> None:
        try:
            accion, datos = self._comandos.get(timeout=espera) if espera else self._comandos.get_nowait()
        except queue.Empty:
            return
        while True:
            if accion == "pausa":
                self.pausado = True
            elif accion == "reanudar":
                self.pausado = False
                self._ultimo_procesado = None
                self._rebase()
            elif accion == "velocidad" and datos.get("velocidad") in VELOCIDADES:
                self.velocidad = datos["velocidad"]
                self._rebase()
            elif accion == "paso":
                self.pausado = True
                if datos.get("cuadros", 1) < 0:
                    self._ir(self.indice - 1)
                else:
                    frame = self._siguiente()
                    if frame is None:
                        self._nueva_vuelta()
                        frame = self._siguiente()
                    if frame is not None:
                        self._procesar(frame)
            elif accion == "ir":
                self._ir(datos.get("cuadro", 0))
            elif accion == "comparar":
                self.comparando = bool(datos.get("activo"))
                if self.pausado and self._frame is not None:
                    self._reanalizar()
            elif accion == "reanalizar" and self.pausado and self._frame is not None:
                self._reanalizar()
            try:
                accion, datos = self._comandos.get_nowait()
            except queue.Empty:
                break
        self._publicar_estado(self._en_escena())

    # --- Procesar un cuadro --------------------------------------------------------------------------

    def _leer(self, recorte: np.ndarray) -> Lectura:
        """El read_plate que recibe el LectorVehiculos: usa el OCR de esta cámara y guarda lo leído para mostrarlo."""
        inicio = time.perf_counter()
        lectura = self.modelos.leer(self.config["ocr"], self.config["modelo_fast"], recorte)
        self._lectura_cuadro = (recorte, lectura, (time.perf_counter() - inicio) * 1000)
        return lectura

    def _detectar(self, frame: np.ndarray):
        config = self.config
        detecciones, ms = self.modelos.detectar(config["detector"], frame)
        umbral = self.modelos.umbral(config)
        clave = self.modelos.detector_usable(config["detector"])
        self._anotar_traza(clave, detecciones)
        return detecciones, ms, umbral, clave

    def _anotar_traza(self, clave: str, detecciones) -> None:
        traza = self.trazas.setdefault(clave, [None] * self.total)
        if 0 <= self.indice < self.total:
            traza[self.indice] = round(max((d.confianza for d in detecciones), default=0.0), 3)

    def _otros_detectores(self, frame: np.ndarray, clave_camara: str) -> dict | None:
        """Con la comparación prendida: lo que ven los otros detectores en este cuadro, cada uno con su umbral de
        validación. Los más lentos bajan los cuadros por segundo de la cámara, y eso también se ve."""
        if not self.comparando:
            return None
        otros = {}
        for clave in self.modelos.disponibles():
            if clave == clave_camara:
                continue
            detecciones, ms = self.modelos.detectar(clave, frame)
            self._anotar_traza(clave, detecciones)
            otros[clave] = {"d": [[*d.caja, round(d.confianza, 3)] for d in detecciones],
                            "u": self.modelos.umbral_de_validacion(clave), "ms": round(ms, 1)}
        return otros

    def _procesar(self, frame: np.ndarray) -> None:
        self._frame = frame
        self._lectura_cuadro = None
        try:
            detecciones, ms_det, umbral, clave = self._detectar(frame)
            aceptadas = [d for d in detecciones if d.confianza >= umbral]
            seguidos = self._seguidor.actualizar(aceptadas)
            self._lector.parametros = self.modelos.parametros
            visibles = self._lector.procesar(frame, seguidos)
            otros = self._otros_detectores(frame, clave)
            self.error = None
        except Exception as error:
            log.exception("Error al procesar un cuadro de %s", self.config["nombre"])
            self.error = f"No se pudo procesar el cuadro: {error}"
            return
        ids = {id(det): id_ for id_, det in seguidos}
        en_escena = visibles or self._en_escena()
        v = principal(en_escena)
        if 0 <= self.indice < self.total:
            self.cinta[self.indice] = CODIGOS.get(v.estado, 0) if v else 0
            if self._lectura_cuadro and self._lectura_cuadro[1].texto:
                self.votos_cuadro[self.indice] = self._lectura_cuadro[1].texto
        self._publicar_cuadro(frame, detecciones, umbral, clave, ms_det, ids, v, otros, analisis=False)
        ahora_ = time.monotonic()
        if self._ultimo_procesado is not None:
            instantaneo = 1 / max(ahora_ - self._ultimo_procesado, 1e-3)
            self.fps = instantaneo if self.fps == 0 else 0.85 * self.fps + 0.15 * instantaneo
        self._ultimo_procesado = ahora_
        self._publicar_estado(en_escena)

    def _reanalizar(self) -> None:
        """En pausa: el mismo cuadro con el modelo o el umbral nuevos. No toca el seguimiento ni la votación."""
        frame = self._frame
        self._lectura_cuadro = None
        detecciones, ms_det, umbral, clave = self._detectar(frame)
        aceptadas = [d for d in detecciones if d.confianza >= umbral]
        mejor = max(aceptadas, key=lambda d: d.caja[2] - d.caja[0], default=None)
        if mejor is not None and mejor.caja[2] - mejor.caja[0] >= self.modelos.parametros.ancho_minimo:
            self._leer(recortar(frame, mejor.caja))
        otros = self._otros_detectores(frame, clave)
        self._publicar_cuadro(frame, detecciones, umbral, clave, ms_det, {}, principal(self._en_escena()), otros,
                              analisis=True)

    def _en_escena(self) -> list[Vehiculo]:
        return list(self._lector.vehiculos.values()) if hasattr(self, "_lector") else []

    def _publicar_cuadro(self, frame, detecciones, umbral, clave, ms_det, ids, v, otros, analisis: bool) -> None:
        alto, ancho = frame.shape[:2]
        telemetria = {
            "c": self.indice, "n": self.total, "w": ancho, "h": alto, "m": clave, "u": round(umbral, 3),
            "d": [[*det.caja, round(det.confianza, 3), det.confianza >= umbral, ids.get(id(det))] for det in detecciones],
            "ms": [round(ms_det, 1), round(self._lectura_cuadro[2], 1) if self._lectura_cuadro else 0],
            "v": self._vehiculo_telemetria(v),
            "a": analisis,
        }
        if otros is not None:
            telemetria["x"] = otros
        if self._lectura_cuadro:
            recorte, lectura, _ = self._lectura_cuadro
            telemetria["o"] = {"crudo": lectura.texto_crudo, "texto": lectura.texto, "formato": lectura.formato,
                               "c": round(lectura.confianza, 3), "w": recorte.shape[1], "h": recorte.shape[0],
                               "img": base64_jpeg(recorte, 480)}
        self.cuadro = (self.cuadro[0] + 1, jpeg(frame, lado_maximo=LADO_MAXIMO),
                       json.dumps(telemetria, separators=(",", ":")).encode())

    @staticmethod
    def _vehiculo_telemetria(v: Vehiculo | None) -> dict | None:
        if v is None:
            return None
        return {"id": v.id, "e": v.estado, "msg": v.mensaje, "p": v.patente,
                "f": formato_exacto(v.patente) if v.patente else None, "votos": dict(v.votacion.votos),
                "vm": v.votacion.votos_minimos, "ancho": v.caja[2] - v.caja[0], "leidos": v.cuadros_leidos}

    # --- El estado que se muestra -------------------------------------------------------------------

    def _resumen(self, v: Vehiculo) -> dict:
        patente = v.patente
        titular = self.modelos.titulares.get(patente) if patente else None
        return {
            "estado": v.estado,
            "mensaje": v.mensaje,
            "patente": patente,
            "formato": formato_exacto(patente) if patente else None,
            "votos": v.votos,
            "votos_minimos": v.votacion.votos_minimos,
            "titular": titular["titular"] if titular else None,
            "suspendido": bool(titular and not titular["activo"]),
        }

    @staticmethod
    def _resumen_libre() -> dict:
        return {"estado": "libre", "mensaje": "Esperando un vehículo", "patente": None, "formato": None, "votos": 0,
                "votos_minimos": 0, "titular": None, "suspendido": False}

    def _publicar_estado(self, en_escena: list[Vehiculo]) -> None:
        ahora_ = time.monotonic()
        v = principal(en_escena)
        segundos = self.modelos.ajustes["segundos_barrera"]
        reciente = self._ultima_final is not None and ahora_ - self._ultima_final[1] < segundos
        if v is not None and (v.final or not reciente):
            resumen = self._resumen(v)
        elif reciente:
            # La última decisión se sigue mostrando mientras la barrera está abierta, aunque ya aparezca el auto
            # siguiente (en el loop, el video vuelve a empezar enseguida). Sobre el video se ve el estado real.
            resumen = self._ultima_final[0]
        else:
            resumen = self._resumen_libre()
        # La barrera se abre con "Permitido" y queda abierta mientras se vea ese vehículo, y unos segundos más.
        if resumen["estado"] == "permitido":
            self._permitido_hasta = ahora_ + segundos
        barrera = ahora_ < self._permitido_hasta
        if self.error:
            resumen = {**resumen, "estado": "error", "mensaje": self.error}
        self.estado = {**resumen, "barrera_abierta": barrera}

    def _al_cambiar(self, v: Vehiculo, anterior: str | None) -> None:
        """Lo llama el LectorVehiculos en cada cambio de estado (PI09): se arma el evento para el registro."""
        resumen = self._resumen(v)
        if v.final:
            self._ultima_final = (resumen, time.monotonic())
        self.al_evento({
            "fecha_hora": ahora(),
            "camara_id": self.id,
            "camara": self.config["nombre"],
            "tipo": self.config["tipo"],
            "vehiculo": f"{self.vuelta}-{v.id}",
            "estado": v.estado,
            "anterior": anterior,
            "mensaje": v.mensaje,
            "patente": resumen["patente"] or "",
            "formato": resumen["formato"] or "",
            "titular": resumen["titular"] or "",
            "suspendido": resumen["suspendido"],
            "confianza": round(v.decision.confianza, 3) if v.decision else "",
            "votos": f"{v.votos}/{v.votacion.votos_minimos}",
            "final": v.final,
            "recorte": base64_jpeg(v.recorte) if v.final else None,
        })

    def publico(self) -> dict:
        return {
            **self.config, **self.estado,
            "modelo": self.modelos.descripcion(self.config),
            "fps": round(self.fps, 1), "vuelta": self.vuelta, "cuadro": self.indice, "total": self.total,
            "pausado": self.pausado, "velocidad": self.velocidad, "comparando": self.comparando, "info": self.info,
        }

    def lineas_de_tiempo(self) -> dict:
        # Copias: el hilo de la cámara las sigue llenando mientras se mandan.
        return {"total": self.total, "fps": self.fps_video,
                "trazas": {clave: list(valores) for clave, valores in list(self.trazas.items())},
                "cinta": list(self.cinta), "votos": dict(list(self.votos_cuadro.items())), "cuadro": self.indice}


class Central:
    """Arranca una cámara por cada configuración y las mantiene al día."""

    def __init__(self, almacen, modelos, al_evento):
        self.almacen = almacen
        self.modelos = modelos
        self.al_evento = al_evento
        self.camaras: dict[str, Camara] = {}
        self._candado = threading.Lock()

    def sincronizar(self) -> None:
        with self._candado:
            configs = {c["id"]: c for c in self.almacen.camaras()}
            for id_ in list(self.camaras):
                if id_ not in configs:
                    self.camaras.pop(id_).detener()
            for orden, (id_, config) in enumerate(configs.items()):
                config = {**config, "orden": orden}
                if id_ in self.camaras:
                    self.camaras[id_].actualizar_config(config)
                else:
                    camara = Camara(config, self.almacen.ruta_video(config["video"]), self.modelos, self.al_evento)
                    self.camaras[id_] = camara
                    camara.iniciar()

    def detener_todas(self) -> None:
        with self._candado:
            camaras, self.camaras = list(self.camaras.values()), {}
        for camara in camaras:
            camara.detener()

    def lista(self) -> list[Camara]:
        return sorted(self.camaras.values(), key=lambda c: c.config.get("orden", 0))

    def estados(self) -> list[dict]:
        return [camara.publico() for camara in self.lista()]


class Eventos:
    """Junta los cambios de estado de todas las cámaras: los numera, los guarda y los manda a los navegadores."""

    def __init__(self, almacen, recientes: int = 200):
        self.almacen = almacen
        self._candado = threading.Lock()
        self._siguiente = almacen.ultimo_id_evento() + 1
        self._recientes: deque[dict] = deque(maxlen=recientes)
        self._suscriptores: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
        self._hoy = date.today().isoformat()
        self._totales = self._contar_hoy()
        for evento in reversed(almacen.eventos(limite=recientes)):
            if evento["final"]:
                self._recientes.append(evento)

    def _contar_hoy(self) -> dict:
        totales = {"ingresos": 0, "egresos": 0, "denegados": 0, "dudosas": 0}
        for evento in self.almacen.eventos():
            if evento["final"] and evento["fecha_hora"].startswith(self._hoy):
                self._sumar(totales, evento)
        return totales

    @staticmethod
    def _sumar(totales: dict, evento: dict) -> None:
        if evento["estado"] == "permitido":
            totales["ingresos" if evento["tipo"] == "entrada" else "egresos"] += 1
        elif evento["estado"] == "denegado":
            totales["denegados"] += 1
        elif evento["estado"] == "no_confiable":
            totales["dudosas"] += 1

    def publicar(self, evento: dict) -> None:
        with self._candado:
            evento = {**evento, "id": self._siguiente}
            self._siguiente += 1
            self.almacen.agregar_evento(evento)
            if evento["final"]:
                hoy = date.today().isoformat()
                if hoy != self._hoy:
                    self._hoy, self._totales = hoy, {k: 0 for k in self._totales}
                self._sumar(self._totales, evento)
                self._recientes.append(evento)
            suscriptores = list(self._suscriptores)
        for loop, cola in suscriptores:
            loop.call_soon_threadsafe(self._encolar, cola, evento)

    @staticmethod
    def _encolar(cola: asyncio.Queue, evento: dict) -> None:
        if not cola.full():  # si un navegador no da abasto, pierde eventos en vez de frenar a las cámaras
            cola.put_nowait(evento)

    def suscribir(self) -> asyncio.Queue:
        cola: asyncio.Queue = asyncio.Queue(maxsize=500)
        with self._candado:
            self._suscriptores.add((asyncio.get_running_loop(), cola))
        return cola

    def desuscribir(self, cola: asyncio.Queue) -> None:
        with self._candado:
            self._suscriptores = {(loop, c) for loop, c in self._suscriptores if c is not cola}

    def recientes(self, cantidad: int = 40) -> list[dict]:
        with self._candado:
            return list(self._recientes)[-cantidad:][::-1]

    def totales(self) -> dict:
        with self._candado:
            return dict(self._totales)
