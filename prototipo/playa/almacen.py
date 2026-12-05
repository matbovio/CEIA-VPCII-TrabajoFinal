"""Los datos locales de la app: videos, cámaras, vehículos autorizados, ajustes y eventos.

- prototipo/videos/: la carpeta de videos. Cada cámara reproduce uno; el mismo video puede usarse en varias.
- prototipo/datos_locales/: cámaras, vehículos autorizados y ajustes.
- prototipo/salidas/: los registros.

Las tres carpetas están fuera de git: tienen videos, patentes y nombres de terceros.
"""

import csv
import json
import re
import shutil
import threading
import uuid
from datetime import date, datetime
from pathlib import Path

import cv2

from catalogo import DETECTORES, MODELOS_FAST, OCRS
from postproceso import formato_exacto, limpiar

PROTOTIPO = Path(__file__).resolve().parent.parent
VIDEOS = PROTOTIPO / "videos"
LOCALES = PROTOTIPO / "datos_locales"
SALIDAS = PROTOTIPO / "salidas"
LISTA_EJEMPLO = PROTOTIPO / "datos" / "autorizadas.csv"

EXTENSIONES_VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".webm"}
COLUMNAS_REGISTRADOS = ["patente", "titular", "vehiculo", "alta", "activo"]
COLUMNAS_EVENTOS = ["id", "fecha_hora", "camara", "tipo", "vehiculo", "estado", "mensaje", "patente", "formato",
                    "titular", "confianza", "votos", "final"]
# Lo que cada cámara puede elegir por su cuenta: el modelo y su umbral.
CAMPOS_MODELO = ("detector", "umbral", "ocr", "modelo_fast")

AJUSTES_POR_DEFECTO = {
    # El modelo con el que arranca cada cámara nueva.
    "detector": "yolo26",
    "umbral": None,  # None: el elegido con validación para ese detector
    "ocr": "fast_plate",
    "modelo_fast": MODELOS_FAST[0],
    # La lectura en video (PI04 y PI09), igual para todas las cámaras.
    "votos_minimos": 3,
    "confianza_minima": 0.5,
    "ancho_minimo": 40,
    "cuadros_maximos": 30,
    "segundos_barrera": 6,
}
# Rango válido de cada parámetro numérico: (mínimo, máximo, tipo).
RANGOS = {
    "umbral": (0.10, 0.95, float),
    "votos_minimos": (1, 15, int),
    "confianza_minima": (0.0, 1.0, float),
    "ancho_minimo": (0, 400, int),
    "cuadros_maximos": (3, 300, int),
    "segundos_barrera": (1, 60, int),
}


class ErrorDeDatos(ValueError):
    """Un dato cargado desde la app que no se puede guardar. El mensaje se muestra tal cual."""


def validar_campos(cambios: dict, permitidos) -> dict:
    """Revisa los valores que llegan de la app. Devuelve solo los permitidos, ya convertidos."""
    validos = {}
    for clave, valor in cambios.items():
        if clave not in permitidos:
            continue
        if clave == "detector" and valor not in DETECTORES:
            raise ErrorDeDatos(f"No hay un detector llamado {valor}.")
        if clave == "ocr" and valor not in OCRS:
            raise ErrorDeDatos(f"No hay un OCR llamado {valor}.")
        if clave == "modelo_fast" and valor not in MODELOS_FAST:
            raise ErrorDeDatos(f"No hay un modelo de fast-plate-ocr llamado {valor}.")
        if clave in RANGOS and not (clave == "umbral" and valor is None):
            minimo, maximo, tipo = RANGOS[clave]
            try:
                valor = tipo(valor)
            except (TypeError, ValueError):
                raise ErrorDeDatos(f"El valor de {clave} tiene que ser un número.") from None
            if not minimo <= valor <= maximo:
                raise ErrorDeDatos(f"El valor de {clave} tiene que estar entre {minimo} y {maximo}.")
        validos[clave] = valor
    return validos


class Almacen:
    def __init__(self, locales: Path = LOCALES, salidas: Path = SALIDAS, videos: Path = VIDEOS,
                 lista_ejemplo: Path = LISTA_EJEMPLO):
        self.locales = Path(locales)
        self.salidas = Path(salidas)
        self.videos = Path(videos)
        self.ruta_registrados = self.locales / "registrados.csv"
        self.ruta_autorizadas = self.locales / "autorizadas.csv"  # la lista que lee el Validador (PI01)
        self.ruta_camaras = self.locales / "camaras.json"
        self.ruta_ajustes = self.locales / "ajustes.json"
        self.ruta_eventos = self.salidas / "eventos.csv"
        self.ruta_registro = self.salidas / "registro.csv"  # el del Validador: una fila por decisión
        self.ruta_registro_pruebas = self.salidas / "registro_pruebas.csv"  # el de la prueba con fotos
        self._candado = threading.RLock()
        for carpeta in (self.locales, self.salidas, self.videos):
            carpeta.mkdir(parents=True, exist_ok=True)
        self._mudar_videos_viejos()
        if not self.ruta_registrados.exists():
            self._sembrar(Path(lista_ejemplo))

    def _mudar_videos_viejos(self) -> None:
        """La primera versión guardaba los videos en datos_locales/videos/: pasan a la carpeta videos/."""
        vieja = self.locales / "videos"
        if not vieja.is_dir():
            return
        for ruta in vieja.iterdir():
            if ruta.suffix.lower() in EXTENSIONES_VIDEO and not (self.videos / ruta.name).exists():
                shutil.move(str(ruta), self.videos / ruta.name)
        if not any(vieja.iterdir()):
            vieja.rmdir()

    # --- Vehículos autorizados (PI11) ---------------------------------------------------------------

    def _sembrar(self, lista_ejemplo: Path) -> None:
        """La primera vez, la lista arranca con las patentes de ejemplo de datos/autorizadas.csv."""
        filas = []
        if lista_ejemplo.exists():
            with open(lista_ejemplo, newline="") as f:
                for fila in csv.DictReader(f):
                    filas.append({"patente": fila["patente"].strip().upper(), "titular": "Vehículo de ejemplo",
                                  "vehiculo": "", "alta": date.today().isoformat(), "activo": "1"})
        self._guardar_registrados(filas)

    def registrados(self) -> list[dict]:
        with self._candado:
            if not self.ruta_registrados.exists():
                return []
            with open(self.ruta_registrados, newline="") as f:
                filas = list(csv.DictReader(f))
        for fila in filas:
            fila["activo"] = fila.get("activo", "1") == "1"
            fila["formato"] = formato_exacto(fila["patente"])
        return filas

    def _guardar_registrados(self, filas: list[dict]) -> None:
        with self._candado:
            with open(self.ruta_registrados, "w", newline="") as f:
                escritor = csv.DictWriter(f, fieldnames=COLUMNAS_REGISTRADOS, extrasaction="ignore")
                escritor.writeheader()
                for fila in sorted(filas, key=lambda fila: fila["patente"]):
                    escritor.writerow({**fila, "activo": "1" if fila["activo"] in (True, "1") else "0"})
            # El Validador lee una lista con la columna patente: se escribe solo con las activas.
            with open(self.ruta_autorizadas, "w", newline="") as f:
                escritor = csv.writer(f)
                escritor.writerow(["patente"])
                for fila in sorted(filas, key=lambda fila: fila["patente"]):
                    if fila["activo"] in (True, "1"):
                        escritor.writerow([fila["patente"]])

    def agregar_registrado(self, patente: str, titular: str, vehiculo: str = "") -> dict:
        patente = limpiar(patente or "")
        titular = (titular or "").strip()
        if not patente:
            raise ErrorDeDatos("Escribí la patente.")
        if formato_exacto(patente) is None:
            raise ErrorDeDatos(f"{patente} no es una patente argentina. Los formatos son ABC123, AB123CD, A123BCD y 123ABC.")
        if not titular:
            raise ErrorDeDatos("Escribí el nombre del titular.")
        with self._candado:
            filas = self.registrados()
            if any(fila["patente"] == patente for fila in filas):
                raise ErrorDeDatos(f"{patente} ya está autorizada.")
            nueva = {"patente": patente, "titular": titular[:80], "vehiculo": (vehiculo or "").strip()[:80],
                     "alta": date.today().isoformat(), "activo": True}
            self._guardar_registrados(filas + [nueva])
        return {**nueva, "formato": formato_exacto(patente)}

    def actualizar_registrado(self, patente: str, cambios: dict) -> dict:
        with self._candado:
            filas = self.registrados()
            fila = next((fila for fila in filas if fila["patente"] == patente), None)
            if fila is None:
                raise ErrorDeDatos(f"{patente} no está en la lista.")
            if "activo" in cambios:
                fila["activo"] = bool(cambios["activo"])
            for campo in ("titular", "vehiculo"):
                if campo in cambios:
                    fila[campo] = str(cambios[campo]).strip()[:80]
            if not fila["titular"]:
                raise ErrorDeDatos("El titular no puede quedar vacío.")
            self._guardar_registrados(filas)
        return fila

    def borrar_registrado(self, patente: str) -> None:
        with self._candado:
            filas = self.registrados()
            if not any(fila["patente"] == patente for fila in filas):
                raise ErrorDeDatos(f"{patente} no está en la lista.")
            self._guardar_registrados([fila for fila in filas if fila["patente"] != patente])

    def titulares(self) -> dict[str, dict]:
        """patente -> {titular, activo}, para mostrar a quién pertenece cada patente leída."""
        return {fila["patente"]: {"titular": fila["titular"], "activo": fila["activo"]} for fila in self.registrados()}

    # --- La carpeta de videos (PI07) ---------------------------------------------------------------

    def lista_videos(self) -> list[dict]:
        """Los videos de la carpeta, con sus datos y las cámaras que los usan."""
        usos: dict[str, list[str]] = {}
        for camara in self.camaras():
            usos.setdefault(camara["video"], []).append(camara["nombre"])
        videos = []
        for ruta in sorted(self.videos.iterdir(), key=lambda r: r.name.lower()):
            if ruta.suffix.lower() in EXTENSIONES_VIDEO:
                videos.append({"archivo": ruta.name, **info_video(ruta), "camaras": usos.get(ruta.name, [])})
        return videos

    def ruta_video(self, archivo: str) -> Path:
        ruta = (self.videos / archivo).resolve()
        if ruta.parent != self.videos.resolve() or not ruta.is_file():
            raise ErrorDeDatos(f"No está el video {archivo} en la carpeta de videos.")
        return ruta

    def guardar_video(self, nombre_original: str, archivo) -> dict:
        """Copia un video subido desde la app a la carpeta de videos."""
        ruta_original = Path(nombre_original or "video.mp4")
        extension = ruta_original.suffix.lower()
        if extension not in EXTENSIONES_VIDEO:
            raise ErrorDeDatos(f"No se puede usar un archivo {extension or 'sin extensión'}: tiene que ser mp4, mov, "
                               "avi, mkv, m4v o webm.")
        base = re.sub(r"[^A-Za-z0-9_-]+", "_", ruta_original.stem).strip("_")[:60] or "video"
        with self._candado:
            destino = self.videos / f"{base}{extension}"
            n = 2
            while destino.exists():
                destino = self.videos / f"{base}_{n}{extension}"
                n += 1
            with open(destino, "wb") as f:
                shutil.copyfileobj(archivo, f)
        info = info_video(destino)
        if info["cuadros"] <= 0:
            destino.unlink()
            raise ErrorDeDatos(f"OpenCV no pudo leer {ruta_original.name}. Probá convertirlo a mp4.")
        return {"archivo": destino.name, **info, "camaras": []}

    def borrar_video(self, archivo: str) -> None:
        ruta = self.ruta_video(archivo)
        usan = [c["nombre"] for c in self.camaras() if c["video"] == archivo]
        if usan:
            raise ErrorDeDatos(f"Lo usa {', '.join(usan)}: quitá esa cámara primero.")
        ruta.unlink()

    # --- Cámaras (PI07) -----------------------------------------------------------------------------

    def camaras(self) -> list[dict]:
        with self._candado:
            if not self.ruta_camaras.exists():
                return []
            camaras = json.loads(self.ruta_camaras.read_text())
        defecto = self.ajustes()
        for camara in camaras:
            camara.setdefault("video", camara.pop("archivo", ""))  # la primera versión lo llamaba "archivo"
            camara.pop("activa", None)  # reemplazado por la pausa
            for campo in CAMPOS_MODELO:
                camara.setdefault(campo, defecto[campo])
        return [c for c in camaras if (self.videos / c["video"]).is_file()]

    def _guardar_camaras(self, camaras: list[dict]) -> None:
        self.ruta_camaras.write_text(json.dumps(camaras, indent=2, ensure_ascii=False))

    def camara(self, id_: str) -> dict:
        camara = next((c for c in self.camaras() if c["id"] == id_), None)
        if camara is None:
            raise ErrorDeDatos("Esa cámara ya no existe.")
        return camara

    def agregar_camara(self, video: str, nombre: str = "", tipo: str = "entrada") -> dict:
        self.ruta_video(video)
        if tipo not in ("entrada", "salida"):
            raise ErrorDeDatos("La cámara tiene que ser de entrada o de salida.")
        with self._candado:
            camaras = self.camaras()
            defecto = self.ajustes()
            camara = {"id": uuid.uuid4().hex[:8], "video": video,
                      "nombre": (nombre or "").strip()[:40] or f"Cámara {len(camaras) + 1}", "tipo": tipo,
                      **{campo: defecto[campo] for campo in CAMPOS_MODELO}}
            self._guardar_camaras(camaras + [camara])  # va al final de la lista
        return camara

    def actualizar_camara(self, id_: str, cambios: dict) -> dict:
        with self._candado:
            camaras = self.camaras()
            camara = next((c for c in camaras if c["id"] == id_), None)
            if camara is None:
                raise ErrorDeDatos("Esa cámara ya no existe.")
            if "nombre" in cambios:
                nombre = str(cambios["nombre"]).strip()[:40]
                if not nombre:
                    raise ErrorDeDatos("La cámara necesita un nombre.")
                camara["nombre"] = nombre
            if "tipo" in cambios:
                if cambios["tipo"] not in ("entrada", "salida"):
                    raise ErrorDeDatos("La cámara tiene que ser de entrada o de salida.")
                camara["tipo"] = cambios["tipo"]
            camara.update(validar_campos(cambios, CAMPOS_MODELO))
            self._guardar_camaras(camaras)
            return camara

    def borrar_camara(self, id_: str) -> None:
        """Quita la cámara. El video queda en la carpeta."""
        with self._candado:
            camaras = self.camaras()
            if not any(c["id"] == id_ for c in camaras):
                raise ErrorDeDatos("Esa cámara ya no existe.")
            self._guardar_camaras([c for c in camaras if c["id"] != id_])

    # --- Ajustes generales (PI07) -------------------------------------------------------------------

    def ajustes(self) -> dict:
        guardados = json.loads(self.ruta_ajustes.read_text()) if self.ruta_ajustes.exists() else {}
        return {**AJUSTES_POR_DEFECTO, **{k: v for k, v in guardados.items() if k in AJUSTES_POR_DEFECTO}}

    def validar_ajustes(self, cambios: dict) -> dict:
        return {**self.ajustes(), **validar_campos(cambios, AJUSTES_POR_DEFECTO)}

    def guardar_ajustes(self, ajustes: dict) -> None:
        self.ruta_ajustes.write_text(json.dumps(ajustes, indent=2))

    # --- Eventos (PI09 y PI10) ----------------------------------------------------------------------

    def agregar_evento(self, evento: dict) -> None:
        with self._candado:
            nuevo = not self.ruta_eventos.exists()
            with open(self.ruta_eventos, "a", newline="") as f:
                escritor = csv.DictWriter(f, fieldnames=COLUMNAS_EVENTOS, extrasaction="ignore")
                if nuevo:
                    escritor.writeheader()
                escritor.writerow({**evento, "final": "1" if evento["final"] else "0"})

    def eventos(self, limite: int | None = None) -> list[dict]:
        """Los eventos guardados, del más nuevo al más viejo."""
        with self._candado:
            if not self.ruta_eventos.exists():
                return []
            with open(self.ruta_eventos, newline="") as f:
                filas = list(csv.DictReader(f))
        filas.reverse()
        for fila in filas:
            fila["id"] = int(fila["id"])
            fila["final"] = fila["final"] == "1"
            fila["confianza"] = float(fila["confianza"]) if fila["confianza"] else None
        return filas[:limite] if limite else filas

    def ultimo_id_evento(self) -> int:
        eventos = self.eventos(limite=1)
        return eventos[0]["id"] if eventos else 0


def info_video(ruta: Path) -> dict:
    captura = cv2.VideoCapture(str(ruta))
    try:
        fps = captura.get(cv2.CAP_PROP_FPS) or 30.0
        cuadros = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))
        if cuadros <= 0 and captura.isOpened():
            ok, _ = captura.read()
            cuadros = 1 if ok else 0
        return {
            "ancho": int(captura.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "alto": int(captura.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": round(fps, 2),
            "cuadros": cuadros,
            "segundos": round(cuadros / fps, 1) if fps else 0,
        }
    finally:
        captura.release()


def miniatura(ruta: Path, lado: int = 320) -> bytes | None:
    """Un cuadro del video, a un tercio de su duración, para elegirlo en la app."""
    captura = cv2.VideoCapture(str(ruta))
    try:
        cuadros = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))
        if cuadros > 3:
            captura.set(cv2.CAP_PROP_POS_FRAMES, cuadros // 3)
        ok, frame = captura.read()
    finally:
        captura.release()
    if not ok:
        return None
    alto, ancho = frame.shape[:2]
    escala = lado / max(alto, ancho)
    if escala < 1:
        frame = cv2.resize(frame, (round(ancho * escala), round(alto * escala)), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")
