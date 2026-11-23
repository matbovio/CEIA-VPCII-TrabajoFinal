"""App de prueba: se suben fotos y se ve cada etapa del pipeline.

Uso:  .venv/bin/streamlit run app.py

Es un mock-up para probar la arquitectura con imágenes. La app final procesa video (PI07).
"""

import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image, ImageOps

from deteccion import DetectorFasterRCNN, DetectorFotoRecortada, DetectorPreentrenado, DetectorYoloPropio
from ocr import OcrEasy, OcrFastPlate
from pipeline import recortar
from postproceso import formato_exacto, limpiar
from validacion import Validador

AQUI = Path(__file__).parent
RUTA_LISTA = AQUI / "datos" / "autorizadas.csv"
RUTA_REGISTRO = AQUI / "salidas" / "registro.csv"

# Colores en BGR para dibujar sobre la imagen, uno por estado.
COLORES = {"permitido": (60, 180, 75), "denegado": (40, 40, 220), "no_confiable": (0, 200, 255)}
ETIQUETAS = {"permitido": "✅ Permitido", "denegado": "⛔ Denegado", "no_confiable": "⚠️ Acérquese a la cámara"}

st.set_page_config(page_title="Control de acceso por patente", layout="wide")


# --- Modelos ---------------------------------------------------------------------------
# Streamlit vuelve a correr TODO el script cada vez que se toca algo en la pantalla.
# cache_resource hace que cada modelo se cargue una sola vez y se reutilice.

@st.cache_resource
def cargar_detector(nombre: str, umbral: float):
    if nombre == DetectorFotoRecortada.nombre:
        return DetectorFotoRecortada()
    if nombre == DetectorYoloPropio.nombre:
        return DetectorYoloPropio(umbral=umbral)
    if nombre == DetectorFasterRCNN.nombre:
        return DetectorFasterRCNN(umbral=umbral)
    return DetectorPreentrenado(umbral=umbral)


@st.cache_resource
def cargar_ocr(nombre: str, modelo_fast: str):
    if nombre == OcrEasy.nombre:
        return OcrEasy()
    return OcrFastPlate(modelo_fast)


@st.cache_resource
def cargar_validador():
    return Validador(RUTA_LISTA, RUTA_REGISTRO)


# --- Barra lateral: configuración y lista de autorizados --------------------------------

with st.sidebar:
    st.header("Configuración")
    detectores = [DetectorPreentrenado.nombre, DetectorFotoRecortada.nombre]
    # Los detectores entrenados por nosotros aparecen solo si están sus pesos (los dejan los notebooks 02 y 03).
    propios = {d.nombre: d for d in (DetectorYoloPropio, DetectorFasterRCNN) if d.disponible()}
    detectores = list(propios) + detectores
    nombre_detector = st.selectbox("Detector", detectores)
    # Cada detector arranca con su umbral: los nuestros, con el que se eligió en validación (mejor F1).
    propio = propios.get(nombre_detector)
    umbral_inicial = propio.umbral_por_defecto() if propio else 0.4
    umbral = st.slider("Confianza mínima del detector", 0.05, 0.95, umbral_inicial, 0.05,
                       key=f"umbral_{nombre_detector}",
                       disabled=nombre_detector == DetectorFotoRecortada.nombre)
    if propio:
        st.caption(f"🔎 {umbral_inicial} es el umbral elegido con validación (mejor F1).")
    nombre_ocr = st.selectbox("OCR", [OcrFastPlate.nombre, OcrEasy.nombre])
    modelo_fast = st.selectbox(
        "Modelo de fast-plate-ocr",
        ["cct-s-v2-global-model", "argentinian-plates-cnn-model", "argentinian-plates-cnn-synth-model"],
        disabled=nombre_ocr != OcrFastPlate.nombre,
    )

    st.header("Patentes autorizadas")
    validador = cargar_validador()
    nueva = limpiar(st.text_input("Agregar patente", placeholder="AB123CD"))
    if st.button("Agregar", disabled=not nueva):
        if formato_exacto(nueva) is None:
            st.error(f"{nueva} no tiene formato de patente argentina.")
        else:
            validador.agregar(nueva)
            st.rerun()
    for patente in sorted(validador.autorizadas):
        col_a, col_b = st.columns([3, 1])
        col_a.code(patente)
        if col_b.button("✕", key=f"sacar_{patente}"):
            validador.sacar(patente)
            st.rerun()


# --- Procesamiento -----------------------------------------------------------------------

def leer_foto(archivo) -> np.ndarray:
    # exif_transpose: las fotos de celular guardan la rotación aparte, en los metadatos.
    # Sin esto, una foto sacada en vertical llega acostada al detector.
    imagen = ImageOps.exif_transpose(Image.open(archivo)).convert("RGB")
    return cv2.cvtColor(np.array(imagen), cv2.COLOR_RGB2BGR)  # Streamlit da RGB; el contrato es BGR


def procesar(frame: np.ndarray, detect, read_plate, validate) -> dict:
    """Corre el pipeline midiendo cuánto tarda cada etapa.

    Hace lo mismo que pipeline.procesar_imagen, pero separado para poder medir tiempos.
    """
    t0 = time.perf_counter()
    detecciones = detect(frame)
    t_det = time.perf_counter() - t0

    filas, t_ocr = [], 0.0
    for det in detecciones:
        recorte = recortar(frame, det.caja)
        t1 = time.perf_counter()
        lectura = read_plate(recorte)
        t_ocr += time.perf_counter() - t1
        filas.append((det, recorte, lectura, validate(lectura)))
    return {"frame": frame, "filas": filas, "ms_deteccion": t_det * 1000, "ms_ocr": t_ocr * 1000}


def dibujar(frame: np.ndarray, filas) -> np.ndarray:
    salida = frame.copy()
    grosor = max(2, frame.shape[1] // 400)  # que la caja se vea igual en fotos chicas y grandes
    for det, _, lectura, decision in filas:
        x1, y1, x2, y2 = det.caja
        color = COLORES[decision.estado]
        cv2.rectangle(salida, (x1, y1), (x2, y2), color, grosor)
        texto = lectura.texto or "?"
        cv2.putText(salida, texto, (x1, max(0, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, grosor * 0.4, color, grosor)
    return cv2.cvtColor(salida, cv2.COLOR_BGR2RGB)


st.title("Control de acceso por patente")
st.caption("Mock-up para probar la arquitectura: detectar → recortar → leer → validar.")

archivos = st.file_uploader("Subí una o varias fotos", type=["jpg", "jpeg", "png"], accept_multiple_files=True)

# Por el mismo motivo que el caché de modelos: si procesáramos en cada recarga del script,
# cada clic en la pantalla agregaría filas repetidas al registro. Por eso se procesa solo
# al apretar el botón, y los resultados se guardan en session_state para mostrarlos.
if st.button("Procesar", type="primary", disabled=not archivos):
    with st.spinner("Cargando modelos y procesando..."):
        detect = cargar_detector(nombre_detector, umbral)
        read_plate = cargar_ocr(nombre_ocr, modelo_fast)
        st.session_state["resultados"] = [
            (archivo.name, procesar(leer_foto(archivo), detect, read_plate, validador)) for archivo in archivos
        ]
        st.session_state["config"] = f"{nombre_detector} + {nombre_ocr}" + (
            f" ({modelo_fast})" if nombre_ocr == OcrFastPlate.nombre else "")

for nombre, res in st.session_state.get("resultados", []):
    st.divider()
    st.subheader(nombre)
    st.caption(f"{st.session_state['config']} · detección {res['ms_deteccion']:.0f} ms · OCR {res['ms_ocr']:.0f} ms")

    col_img, col_det = st.columns([3, 2])
    col_img.image(dibujar(res["frame"], res["filas"]), use_container_width=True)

    with col_det:
        if not res["filas"]:
            st.warning("No se detectó ninguna patente.")
        for i, (det, recorte, lectura, decision) in enumerate(res["filas"], start=1):
            st.markdown(f"**Patente {i}** · {ETIQUETAS[decision.estado]}")
            st.image(cv2.cvtColor(recorte, cv2.COLOR_BGR2RGB), width=260)
            st.table(pd.DataFrame({
                "dato": ["texto crudo del OCR", "patente normalizada", "formato", "confianza OCR", "confianza detector",
                         "tamaño del recorte"],
                "valor": [repr(lectura.texto_crudo), lectura.texto or "— (no encaja en ningún formato)",
                          lectura.formato or "—", f"{lectura.confianza:.2f}", f"{det.confianza:.2f}",
                          f"{recorte.shape[1]}×{recorte.shape[0]} px"],
            }).set_index("dato"))

st.divider()
st.subheader("Registro de decisiones")
if RUTA_REGISTRO.exists():
    st.dataframe(pd.read_csv(RUTA_REGISTRO).iloc[::-1], use_container_width=True, hide_index=True)
else:
    st.caption("Todavía no hay decisiones registradas.")
