"""Procesa un video entero con el pipeline de video y deja el resultado dibujado (tarea PI05).

Pasa por todo lo de video: detección, seguimiento (PI03), votación (PI04), estados (PI09) y dibujo (PI05). A
diferencia de la app, no saltea cuadros por falta de tiempo: procesa todos, o uno de cada N con --cada N.

Uso, desde prototipo/:
    .venv/bin/python herramientas/procesar_video.py <video> [--detector yolo26] [--ocr fast_plate] [--cada 1]

Deja el video dibujado en salidas/, que está fuera de git porque tiene patentes de terceros.
"""

import argparse
import sys
import tempfile
import time
from pathlib import Path

import cv2

PROTOTIPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROTOTIPO))

from catalogo import DETECTORES, MODELOS_FAST, OCRS, crear_detector, crear_ocr  # noqa: E402
from estados import LectorVehiculos, Parametros  # noqa: E402
from overlay import dibujar  # noqa: E402
from seguimiento import Seguidor  # noqa: E402
from validacion import Validador  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video", type=Path)
    parser.add_argument("--detector", choices=list(DETECTORES), default="yolo26")
    parser.add_argument("--umbral", type=float, default=None, help="por defecto, el elegido con validación")
    parser.add_argument("--ocr", choices=list(OCRS), default="fast_plate")
    parser.add_argument("--modelo-fast", choices=MODELOS_FAST, default=MODELOS_FAST[0])
    parser.add_argument("--cada", type=int, default=1, help="procesar uno de cada N cuadros")
    parser.add_argument("--lista", type=Path, default=PROTOTIPO / "datos" / "autorizadas.csv")
    parser.add_argument("--salida", type=Path, default=None)
    parser.add_argument("--sin-regla-un-vehiculo", action="store_true",
                        help="solo ByteTrack, sin unir los huecos del detector (para comparar, ver PI03)")
    args = parser.parse_args()

    entrada = cv2.VideoCapture(str(args.video))
    if not entrada.isOpened():
        sys.exit(f"No se pudo abrir {args.video}")
    fps = entrada.get(cv2.CAP_PROP_FPS) or 30
    ancho, alto = int(entrada.get(cv2.CAP_PROP_FRAME_WIDTH)), int(entrada.get(cv2.CAP_PROP_FRAME_HEIGHT))
    salida_ruta = args.salida or PROTOTIPO / "salidas" / f"{args.video.stem}_procesado.mp4"
    salida_ruta.parent.mkdir(parents=True, exist_ok=True)
    salida = cv2.VideoWriter(str(salida_ruta), cv2.VideoWriter_fourcc(*"mp4v"), fps / args.cada, (ancho, alto))

    detect = crear_detector(args.detector, args.umbral)
    read_plate = crear_ocr(args.ocr, args.modelo_fast)
    # El registro de esta herramienta va a un archivo temporal: no se mezcla con el de la app.
    validate = Validador(args.lista, Path(tempfile.mkdtemp()) / "registro.csv")
    parametros = Parametros()

    cambios = []

    def al_cambiar(vehiculo, anterior):
        cambios.append((lector.cuadro, vehiculo.id, anterior, vehiculo.estado, vehiculo.mensaje, vehiculo.patente,
                        vehiculo.votos))

    seguidor = Seguidor(parametros.cuadros_perdido, un_vehiculo_por_escena=not args.sin_regla_un_vehiculo)
    lector = LectorVehiculos(read_plate, validate, parametros, al_cambiar)
    vistos = {}  # id -> Vehiculo
    ids_en_orden = []  # el ID de cada cuadro con patente, para contar los cambios de ID
    sin_deteccion, racha, racha_maxima = 0, 0, 0

    procesados, indice, inicio = 0, -1, time.perf_counter()
    while True:
        ok, frame = entrada.read()
        if not ok:
            break
        indice += 1
        if indice % args.cada:
            continue
        detecciones = detect(frame)
        racha = 0 if detecciones else racha + 1
        sin_deteccion += not detecciones
        racha_maxima = max(racha_maxima, racha)
        visibles = lector.procesar(frame, seguidor.actualizar(detecciones))
        for v in visibles:
            vistos[v.id] = v
            if not ids_en_orden or ids_en_orden[-1] != v.id:
                ids_en_orden.append(v.id)
        salida.write(dibujar(frame, visibles, parametros.votos_minimos))
        procesados += 1
    lector.cerrar()
    segundos = time.perf_counter() - inicio
    entrada.release()
    salida.release()

    print(f"{procesados} cuadros procesados en {segundos:.1f} s: {procesados / segundos:.1f} FPS "
          f"({args.detector} + {args.ocr}, uno de cada {args.cada})")
    print(f"Cuadros sin detección: {sin_deteccion} (la racha más larga, {racha_maxima} seguidos)")
    regla = "sin" if args.sin_regla_un_vehiculo else "con"
    print(f"IDs en orden de aparición ({regla} la regla de un vehículo por escena): {ids_en_orden}")
    print("\nCambios de estado (cuadro procesado, vehículo, de → a, mensaje, patente, votos):")
    for cuadro, id_, anterior, estado, mensaje, patente, votos in cambios:
        print(f"  {cuadro:4d}  #{id_}  {anterior or '—'} → {estado}  «{mensaje}»  {patente or '—'}  {votos} votos")
    print("\nVehículos confirmados:")
    for id_, v in sorted(vistos.items()):
        if v.confirmado:
            print(f"  #{id_}: {v.cuadros} cuadros, OCR en {v.cuadros_leidos}, votos {dict(v.votacion.votos)}, "
                  f"final: {v.estado}")
    descartados = sum(1 for v in vistos.values() if not v.confirmado)
    print(f"Descartados como ruido (menos de {parametros.cuadros_minimos} cuadros): {descartados}")
    print(f"\nVideo dibujado: {salida_ruta}")


if __name__ == "__main__":
    main()
