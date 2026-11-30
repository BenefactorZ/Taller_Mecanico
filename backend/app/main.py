import secrets
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .cabeceras import agregar_cabeceras
from .config import settings
from .limites import consumir, devolver, ip_de, reiniciar
from .customers.administracion import router as clientes_admin_router
from .customers.api import regla_incumplida_handler, router as customers_router
from .customers.dominio import ReglaIncumplida
from .database import Base, engine, get_db
from .email_service import send_reset_code
from .catalogos import sembrar_status
from .cuentas_api import router as cuentas_router
from .migraciones import migrar
from .models import PasswordResetCode, Role, User
from .empleados_api import router as empleados_router
from .permisos import requiere, router as permisos_router, sembrar_permisos, usuario_con_permisos
from .roles_api import resolver_rol_empleado, router as roles_router, sembrar_roles_sistema
from .talleres.administracion import router as talleres_admin_router
from .talleres.api import catalogo as catalogo_router, router as talleres_router
from .vehiculos.api import router as vehiculos_router
from .schemas import LoginRequest, RecoveryRequest, ResetPasswordRequest, TokenResponse, UserCreate, UserResponse, VerifyCodeRequest
from .security import create_access_token, current_user, hash_password, verify_password


app = FastAPI(
    title="Taller Mecánico - Seguridad",
    docs_url="/docs" if settings.enable_api_docs else None,
    redoc_url="/redoc" if settings.enable_api_docs else None,
    openapi_url="/openapi.json" if settings.enable_api_docs else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        *settings.origenes_extra,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
agregar_cabeceras(app, settings.enable_api_docs)  # va después de CORS para cubrir también sus respuestas


app.include_router(clientes_admin_router)
app.include_router(customers_router)
app.include_router(vehiculos_router)
app.include_router(cuentas_router)
app.include_router(roles_router)
app.include_router(empleados_router)
app.include_router(permisos_router)
app.include_router(talleres_router)
app.include_router(talleres_admin_router)
app.include_router(catalogo_router)
app.add_exception_handler(ReglaIncumplida, regla_incumplida_handler)


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        sembrar_status(db)  # los estatus deben existir antes de agregar las claves foráneas de bin_status
    migrar(engine)
    with Session(engine) as db:
        sembrar_roles_sistema(db)  # requiere las columnas que agrega la migración
        sembrar_permisos(db)
    if settings.bootstrap_admin_email and settings.bootstrap_admin_password:
        with Session(engine) as db:
            if not db.scalar(select(User).where(User.email == settings.bootstrap_admin_email.lower())):
                db.add(User(full_name="Administrador inicial", email=settings.bootstrap_admin_email.lower(), password_hash=hash_password(settings.bootstrap_admin_password), role=Role.ADMINISTRADOR, branch=None))
                db.commit()


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    correo, ip = payload.email.lower(), ip_de(request)
    # El intento se cuenta antes de verificar, exista o no la cuenta (así no se revela cuáles existen)
    consumir(db, "login-ip", ip, settings.login_max_attempts_ip)
    consumir(db, "login", correo, settings.login_max_attempts)
    user = db.scalar(select(User).where(User.email == correo))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales inválidas")
    reiniciar(db, "login", correo)
    devolver(db, "login-ip", ip)
    return TokenResponse(access_token=create_access_token(user), user=usuario_con_permisos(user, db))


@app.post("/api/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Cierra todas las sesiones de la cuenta: cualquier token emitido hasta ahora deja de servir."""
    user.session_version = User.session_version + 1
    db.commit()


@app.get("/api/auth/me", response_model=UserResponse)
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return usuario_con_permisos(user, db)


@app.post("/api/auth/recovery", status_code=status.HTTP_202_ACCEPTED)
def request_recovery(payload: RecoveryRequest, request: Request, db: Session = Depends(get_db)):
    consumir(db, "codigo-ip", ip_de(request), settings.reset_max_requests_ip)
    consumir(db, "codigo", payload.email.lower(), settings.reset_max_requests)
    # SQL Server no soporta "IS 1": se usa "== True" para que genere "= 1"
    user = db.scalar(select(User).where(User.email == payload.email.lower(), User.is_active == True))  # noqa: E712
    if user:
        code = f"{secrets.randbelow(1_000_000):06d}"
        # Sólo vale el último código: los anteriores sin usar se anulan
        db.execute(update(PasswordResetCode).where(PasswordResetCode.user_id == user.id, PasswordResetCode.used_at.is_(None)).values(used_at=datetime.utcnow()))
        db.add(PasswordResetCode(user_id=user.id, code_hash=hash_password(code), expires_at=datetime.utcnow() + timedelta(minutes=settings.reset_code_minutes)))
        db.commit()
        send_reset_code(user.email, code)
    return {"message": "Si el correo está registrado, enviamos un código de recuperación."}


def valid_reset(payload: VerifyCodeRequest, db: Session) -> tuple[User, PasswordResetCode]:
    # El mismo mensaje en todos los casos: no revela si la cuenta existe ni si tiene un código pendiente
    invalido = HTTPException(status_code=400, detail=f"Código inválido o vencido. Tras {settings.reset_code_max_attempts} intentos fallidos debe pedir uno nuevo.")
    user = db.scalar(select(User).where(User.email == payload.email.lower(), User.is_active == True))  # noqa: E712
    if not user:
        raise invalido
    reset = db.scalar(select(PasswordResetCode).where(PasswordResetCode.user_id == user.id).order_by(PasswordResetCode.id.desc()).limit(1))
    if not reset or reset.used_at or reset.expires_at < datetime.utcnow():
        raise invalido
    # El intento se aparta antes de comparar: con el máximo agotado, ni el código correcto sirve
    apartado = db.execute(update(PasswordResetCode)
                          .where(PasswordResetCode.id == reset.id, PasswordResetCode.used_at.is_(None), PasswordResetCode.attempts < settings.reset_code_max_attempts)
                          .values(attempts=PasswordResetCode.attempts + 1)).rowcount
    db.commit()
    if not apartado or not verify_password(payload.code, reset.code_hash):
        raise invalido
    db.execute(update(PasswordResetCode).where(PasswordResetCode.id == reset.id).values(attempts=PasswordResetCode.attempts - 1))  # acertó: no cuenta
    db.commit()
    return user, reset


@app.post("/api/auth/recovery/verify")
def verify_recovery_code(payload: VerifyCodeRequest, db: Session = Depends(get_db)):
    valid_reset(payload, db)
    return {"message": "Código verificado"}


@app.post("/api/auth/recovery/reset")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user, reset = valid_reset(payload, db)
    user.password_hash = hash_password(payload.new_password)
    user.session_version = User.session_version + 1  # cierra las sesiones abiertas con la contraseña anterior
    reset.used_at = datetime.utcnow()
    db.commit()
    reiniciar(db, "login", payload.email.lower())  # quien demostró controlar el correo puede volver a ingresar
    return {"message": "Contraseña actualizada"}


@app.post("/api/users/employees", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_employee(payload: UserCreate, db: Session = Depends(get_db), _: User = Depends(requiere("empleados.alta"))):
    # El rol sale de la tabla de roles: uno de empleado de fábrica o uno personalizado activo (role = PERSONALIZADO + role_definition_id)
    rol, rol_id = resolver_rol_empleado(db, payload.role)
    employee = User(full_name=payload.full_name.strip(), email=payload.email.lower(), password_hash=hash_password(payload.password), role=rol, role_definition_id=rol_id, branch=payload.branch.strip() if payload.branch else None)
    db.add(employee)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un usuario con ese correo")
    db.refresh(employee)
    return employee


@app.get("/api/work-orders", dependencies=[Depends(requiere("ordenes.consultar"))])
def list_work_orders():
    return {"message": "Acceso autorizado a órdenes de trabajo"}


@app.post("/api/receptions", dependencies=[Depends(requiere("recepciones.registrar"))])
def register_reception():
    return {"message": "Recepción registrada"}


@app.patch("/api/work-orders/{order_id}/corrections", dependencies=[Depends(requiere("ordenes.corregir"))])
def correct_work_order(order_id: int):
    return {"message": f"Orden {order_id} corregida"}


@app.post("/api/work-orders/{order_id}/diagnostics", dependencies=[Depends(requiere("diagnosticos.registrar"))])
def register_diagnostic(order_id: int):
    return {"message": f"Diagnóstico de la orden {order_id} registrado"}


@app.get("/api/notifications", dependencies=[Depends(requiere("notificaciones.consultar"))])
def client_notifications():
    return {"message": "Notificaciones disponibles"}
