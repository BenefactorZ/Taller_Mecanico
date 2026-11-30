"""Cabeceras de seguridad de la API. Las del frontend se generan al compilar (`frontend/vite.config.ts` → `dist/serve.json`)."""
from fastapi import FastAPI, Request

CABECERAS = {
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000",  # el navegador sólo la aplica cuando la respuesta llega por HTTPS
}
CSP_API = "default-src 'none'; frame-ancestors 'none'"
CSP_DOCUMENTACION = "frame-ancestors 'none'"  # Swagger y ReDoc cargan sus propios scripts desde un CDN
RUTAS_DOCUMENTACION = ("/docs", "/redoc")


def agregar_cabeceras(app: FastAPI, documentacion: bool) -> None:
    @app.middleware("http")
    async def cabeceras_seguridad(request: Request, call_next):
        respuesta = await call_next(request)
        for nombre, valor in CABECERAS.items():
            respuesta.headers.setdefault(nombre, valor)
        es_documentacion = documentacion and request.url.path.startswith(RUTAS_DOCUMENTACION)
        respuesta.headers.setdefault("Content-Security-Policy", CSP_DOCUMENTACION if es_documentacion else CSP_API)
        if request.url.path.startswith("/api/"):
            respuesta.headers.setdefault("Cache-Control", "no-store")  # las respuestas con tokens o datos no se guardan en caché
        return respuesta
