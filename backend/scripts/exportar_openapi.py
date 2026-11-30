"""Genera el archivo OpenAPI de la API sin publicar la documentación, para las pruebas de seguridad (Wapiti `--swagger`).

Uso, desde backend/:
    python scripts/exportar_openapi.py salida.json

Deja fuera `/api/auth/logout`: si un escáner lo llamara con sesión, invalidaría su propio token a media prueba.
No se conecta a la base de datos.
"""
import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.main import app  # noqa: E402

EXCLUIDAS = ("/api/auth/logout",)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("salida", type=Path)
    args = parser.parse_args()
    esquema = app.openapi()
    for ruta in EXCLUIDAS:
        esquema["paths"].pop(ruta, None)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(esquema, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(esquema['paths'])} rutas exportadas a {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
