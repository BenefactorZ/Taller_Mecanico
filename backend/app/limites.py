"""Límite de intentos para frenar la fuerza bruta en el inicio de sesión y en la recuperación de contraseña.

Cada intento se aparta **antes** de verificarlo (con un UPDATE condicional), así que varias peticiones simultáneas no pueden
saltarse el máximo. La cuenta se guarda en la base de datos: sobrevive a un reinicio de la API.
"""
import hashlib
from datetime import datetime, timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import DateTime, Integer, String, delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from .config import settings
from .database import Base


class LimiteIntentos(Base):
    __tablename__ = "limites_intentos"

    # Huella SHA-256 de «acción + valor»: la tabla no guarda correos ni direcciones IP
    clave: Mapped[str] = mapped_column(String(64), primary_key=True)
    intentos: Mapped[int] = mapped_column(Integer, nullable=False)
    vence: Mapped[datetime] = mapped_column(DateTime, nullable=False)


def ip_de(request: Request) -> str:
    """Dirección de quien llama. Detrás de un proxy local (cloudflared), uvicorn ya la toma de X-Forwarded-For."""
    return request.client.host if request.client else "desconocida"


def _clave(accion: str, valor: str) -> str:
    return hashlib.sha256(f"{accion}:{valor.strip().lower()}".encode()).hexdigest()


def _demasiados(segundos: float) -> HTTPException:
    espera = max(int(segundos) + 1, 1)
    minutos = -(-espera // 60)
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Demasiados intentos. Espere {minutos} min antes de volver a intentarlo.",
                         headers={"Retry-After": str(espera)})


def consumir(db: Session, accion: str, valor: str, maximo: int) -> None:
    """Aparta un intento; responde 429 si ya se agotaron. Al llegar al máximo, el bloqueo cuenta desde ese último intento."""
    clave = _clave(accion, valor)
    ahora = datetime.utcnow()
    bloqueo = timedelta(minutes=settings.lockout_minutes)
    db.execute(delete(LimiteIntentos).where(LimiteIntentos.clave == clave, LimiteIntentos.vence <= ahora))
    db.commit()
    for _ in range(2):  # la segunda vuelta cubre dos primeras peticiones simultáneas
        apartado = db.execute(update(LimiteIntentos).where(LimiteIntentos.clave == clave, LimiteIntentos.intentos < maximo)
                              .values(intentos=LimiteIntentos.intentos + 1)).rowcount
        if apartado:
            db.execute(update(LimiteIntentos).where(LimiteIntentos.clave == clave, LimiteIntentos.intentos >= maximo).values(vence=ahora + bloqueo))
            db.commit()
            return
        vence = db.scalar(select(LimiteIntentos.vence).where(LimiteIntentos.clave == clave))
        if vence:
            db.rollback()
            raise _demasiados((vence - ahora).total_seconds())
        try:
            db.add(LimiteIntentos(clave=clave, intentos=1, vence=ahora + bloqueo))
            db.commit()
            return
        except IntegrityError:
            db.rollback()
    raise _demasiados(bloqueo.total_seconds())


def devolver(db: Session, accion: str, valor: str) -> None:
    """El intento resultó correcto: no cuenta."""
    db.execute(update(LimiteIntentos).where(LimiteIntentos.clave == _clave(accion, valor), LimiteIntentos.intentos > 0)
               .values(intentos=LimiteIntentos.intentos - 1))
    db.commit()


def reiniciar(db: Session, accion: str, valor: str) -> None:
    db.execute(delete(LimiteIntentos).where(LimiteIntentos.clave == _clave(accion, valor)))
    db.commit()
