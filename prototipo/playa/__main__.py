"""Levanta la app de la playa:  .venv/bin/python -m playa  (desde prototipo/)."""

import argparse
import logging

import uvicorn

from playa.servidor import CLAVE, USUARIO, crear_app


def main() -> None:
    parser = argparse.ArgumentParser(description="App de la playa de estacionamiento (PI07).")
    parser.add_argument("--puerto", type=int, default=8000)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    print(f"\n  Garita · control de acceso por patente\n"
          f"  Abrí http://127.0.0.1:{args.puerto} y entrá con usuario «{USUARIO}» y clave «{CLAVE}».\n"
          f"  Los videos de las cámaras van en prototipo/videos/. Ctrl+C para cortar.\n", flush=True)
    # Solo 127.0.0.1: la app corre local (Alcance) y el login es de demo.
    uvicorn.run(crear_app(), host="127.0.0.1", port=args.puerto, log_level="warning")


if __name__ == "__main__":
    main()
