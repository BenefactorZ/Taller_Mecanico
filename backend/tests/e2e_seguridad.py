"""Prueba de punta a punta de las medidas de seguridad: cabeceras, documentación apagada, límite de intentos en el inicio de sesión
y en la recuperación de contraseña, invalidación de sesiones (cierre y cambio de contraseña), duración del token y migración.
Usa SQLite temporal: no toca SQL Server ni backend/uploads.

Requisito de desarrollo: pip install -r requirements-dev.txt
Ejecución, desde backend/:   python tests/e2e_seguridad.py
"""
import os, sys, tempfile

_BASE = tempfile.mkdtemp(prefix="taller_seg_")
os.environ.update(DATABASE_URL=os.environ.get("E2E_DATABASE_URL") or "sqlite:///" + os.path.join(_BASE, "prueba.db").replace("\\", "/"), UPLOADS_DIR=os.path.join(_BASE, "subidas"),
                  JWT_SECRET="x" * 40, BOOTSTRAP_ADMIN_EMAIL="admin@example.com", BOOTSTRAP_ADMIN_PASSWORD="AdminPrueba12345!",
                  ACCESS_TOKEN_MINUTES="30", ENABLE_API_DOCS="false", LOGIN_MAX_ATTEMPTS="5", LOGIN_MAX_ATTEMPTS_IP="30",
                  RESET_CODE_MAX_ATTEMPTS="5", RESET_MAX_REQUESTS="3", RESET_MAX_REQUESTS_IP="20", LOCKOUT_MINUTES="15", SMTP_HOST="")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine, delete, inspect, select, text, update
from sqlalchemy.orm import Session

import app.main as principal
from app.database import engine
from app.limites import LimiteIntentos
from app.migraciones import migrar
from app.models import PasswordResetCode, User

fallos = []
def esperar(nombre, real, esperado):
    ok = real == esperado
    print(("OK   " if ok else "FALLA"), nombre, "" if ok else f"-> {real!r} (esperado {esperado!r})")
    if not ok: fallos.append(nombre)

codigos: list[str] = []
principal.send_reset_code = lambda correo, codigo: codigos.append(codigo)  # captura el código en lugar de enviarlo

ADMIN, CLAVE_ADMIN, NUEVA = "admin@example.com", "AdminPrueba12345!", "OtraClaveSegura123!"
with TestClient(principal.app) as c:
    def entrar(correo=ADMIN, clave=CLAVE_ADMIN): return c.post("/api/auth/login", json={"email": correo, "password": clave})
    def cabecera(r): return {"Authorization": "Bearer " + r.json()["access_token"]}
    def sesion(cab): return c.get("/api/auth/me", headers=cab).status_code
    def olvidar_limites():
        with Session(engine) as db: db.execute(delete(LimiteIntentos)); db.commit()

    # ---------- cabeceras y documentación ----------
    for etiqueta, r in (("respuesta 401/403", c.get("/api/auth/me")), ("ruta inexistente", c.get("/no-existe")), ("inicio de sesión", entrar())):
        esperar(f"cabeceras en {etiqueta}", (r.headers.get("x-frame-options"), r.headers.get("x-content-type-options"), r.headers.get("referrer-policy"),
                r.headers.get("strict-transport-security"), r.headers.get("content-security-policy")),
                ("DENY", "nosniff", "no-referrer", "max-age=31536000", "default-src 'none'; frame-ancestors 'none'"))
    esperar("las respuestas de la API no se guardan en caché", entrar().headers.get("cache-control"), "no-store")
    for ruta in ("/docs", "/redoc", "/openapi.json"):
        esperar(f"{ruta} apagado -> 404", c.get(ruta).status_code, 404)
    esperar("el esquema se puede generar sin publicarlo", len(principal.app.openapi()["paths"]) > 20, True)

    # ---------- duración del token ----------
    datos = jwt.get_unverified_claims(entrar().json()["access_token"])
    restante = datos["exp"] - datetime.now().timestamp()
    esperar("el token dura 30 minutos", 29 * 60 < restante <= 30 * 60 + 5, True)

    # ---------- cierre de sesión ----------
    uno, dos = cabecera(entrar()), cabecera(entrar())
    esperar("dos sesiones activas", (sesion(uno), sesion(dos)), (200, 200))
    esperar("cerrar sesión -> 204", c.post("/api/auth/logout", headers=uno).status_code, 204)
    esperar("los tokens anteriores dejan de servir", (sesion(uno), sesion(dos)), (401, 401))
    esperar("se puede volver a entrar", sesion(cabecera(entrar())), 200)
    with Session(engine) as db: usuario = db.scalar(select(User).where(User.email == ADMIN))
    sin_version = jwt.encode({"sub": str(usuario.id), "role": "ADMINISTRADOR", "exp": datetime.now().timestamp() + 600}, "x" * 40, algorithm="HS256")
    esperar("un token sin versión de sesión se rechaza", sesion({"Authorization": "Bearer " + sin_version}), 401)

    # ---------- límite del inicio de sesión ----------
    olvidar_limites()
    esperar("cinco fallos responden 401", [entrar(clave="incorrecta123").status_code for _ in range(5)], [401] * 5)
    r = entrar(clave="incorrecta123")
    esperar("el sexto responde 429", (r.status_code, int(r.headers.get("retry-after", 0)) > 0), (429, True))
    esperar("bloqueada, ni la contraseña correcta entra", entrar().status_code, 429)
    esperar("el bloqueo no distingue mayúsculas del correo", entrar(correo="ADMIN@example.com").status_code, 429)
    esperar("una cuenta inexistente se limita igual", [entrar(correo="nadie@example.com").status_code for _ in range(6)], [401] * 5 + [429])
    with Session(engine) as db:
        claves = db.scalars(select(LimiteIntentos.clave)).all()
        esperar("la tabla no guarda correos ni direcciones", any("@" in k or "testclient" in k for k in claves), False)
        db.execute(update(LimiteIntentos).values(vence=datetime.utcnow() - timedelta(seconds=1))); db.commit()
    esperar("pasado el bloqueo se puede entrar", entrar().status_code, 200)
    olvidar_limites()
    for _ in range(4): entrar(clave="incorrecta123")
    esperar("acertar reinicia la cuenta de fallos", [entrar().status_code] + [entrar(clave="incorrecta123").status_code for _ in range(5)], [200] + [401] * 5)
    olvidar_limites()
    esperar("los aciertos no gastan el límite por dirección", {entrar().status_code for _ in range(35)}, {200})
    olvidar_limites()
    estados = [entrar(correo=f"rocio{i}@example.com").status_code for i in range(31)]
    esperar("repartir intentos entre cuentas topa con el límite por dirección", (estados.count(401), estados[-1]), (30, 429))
    olvidar_limites()
    with ThreadPoolExecutor(max_workers=8) as hilos:
        paralelos = list(hilos.map(lambda _: entrar(clave="incorrecta123").status_code, range(16)))
    esperar("peticiones simultáneas no superan el máximo", paralelos.count(401), 5)

    # ---------- recuperación de contraseña ----------
    olvidar_limites()
    def pedir(correo=ADMIN): return c.post("/api/auth/recovery", json={"email": correo}).status_code
    def verificar(codigo): return c.post("/api/auth/recovery/verify", json={"email": ADMIN, "code": codigo}).status_code
    def cambiar(codigo, clave=NUEVA): return c.post("/api/auth/recovery/reset", json={"email": ADMIN, "code": codigo, "new_password": clave}).status_code
    esperar("pedir un código", pedir(), 202)
    bueno = codigos[-1]; malo = "000000" if bueno != "000000" else "111111"
    esperar("cuatro códigos erróneos", [verificar(malo) for _ in range(4)], [400] * 4)
    esperar("el correcto todavía sirve y verificar no gasta intentos", (verificar(bueno), verificar(bueno)), (200, 200))
    esperar("quinto error", cambiar(malo), 400)
    esperar("agotados los intentos, el código correcto ya no sirve", (verificar(bueno), cambiar(bueno)), (400, 400))
    esperar("pedir otro código", pedir(), 202)
    anterior = codigos[-1]
    esperar("pedir un tercero", pedir(), 202)
    actual = codigos[-1]
    if anterior != actual: esperar("un código reemplazado no sirve", verificar(anterior), 400)
    esperar("el cuarto pedido responde 429", pedir(), 429)
    esperar("pedir para una cuenta inexistente se limita igual", [pedir("nadie@example.com") for _ in range(4)], [202] * 3 + [429])

    # ---------- cambio de contraseña ----------
    for _ in range(5): entrar(clave="incorrecta123")
    esperar("cuenta bloqueada antes del cambio", entrar().status_code, 429)
    with Session(engine) as db:
        db.execute(delete(LimiteIntentos)); db.commit()
    previa = cabecera(entrar())
    for _ in range(5): entrar(clave="incorrecta123")
    esperar("cambiar la contraseña con el código vigente", cambiar(actual), 200)
    esperar("el token anterior al cambio deja de servir", sesion(previa), 401)
    esperar("el código no se reutiliza", cambiar(actual, "TerceraClave12345!"), 400)
    esperar("la contraseña nueva entra aunque la cuenta estaba bloqueada", entrar(clave=NUEVA).status_code, 200)
    esperar("la contraseña anterior ya no entra", entrar().status_code, 401)

# ---------- migración sobre una base anterior ----------
viejo = create_engine("sqlite:///" + os.path.join(_BASE, "vieja.db").replace("\\", "/"))
with viejo.begin() as conexion:
    conexion.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, full_name VARCHAR(140), role_definition_id INT, bin_status INT)"))
    conexion.execute(text("CREATE TABLE password_reset_codes (id INTEGER PRIMARY KEY, user_id INT)"))
    conexion.execute(text("INSERT INTO users (id, full_name) VALUES (1, 'Cuenta previa')"))
hechos = migrar(viejo)
esperar("la migración agrega las columnas nuevas", sorted(hechos), ["password_reset_codes.attempts", "users.session_version"])
with viejo.connect() as conexion:
    esperar("las filas existentes quedan intactas, en versión 0", tuple(conexion.execute(text("SELECT full_name, session_version FROM users")).one()), ("Cuenta previa", 0))
esperar("la migración es idempotente", migrar(viejo), [])

print(f"\n{'TODO CORRECTO' if not fallos else f'{len(fallos)} FALLAS: {fallos}'}")
sys.exit(1 if fallos else 0)
