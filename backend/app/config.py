from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str
    # Duración de la sesión. Se admite hasta 240 sólo para pruebas largas (p. ej. Wapiti con sesión)
    access_token_minutes: int = Field(default=30, ge=5, le=240)
    reset_code_minutes: int = 15
    # Documentación interactiva (/docs, /redoc, /openapi.json): apagada salvo que se pida para desarrollo
    enable_api_docs: bool = False
    # Límites contra fuerza bruta. Al agotarse, se bloquea durante `lockout_minutes`
    login_max_attempts: int = Field(default=5, ge=1)  # fallos de inicio de sesión por cuenta
    login_max_attempts_ip: int = Field(default=30, ge=1)  # fallos de inicio de sesión por dirección
    reset_code_max_attempts: int = Field(default=5, ge=1)  # fallos por código de recuperación
    reset_max_requests: int = Field(default=3, ge=1)  # códigos pedidos por cuenta
    reset_max_requests_ip: int = Field(default=20, ge=1)  # códigos pedidos por dirección
    lockout_minutes: int = Field(default=15, ge=1)
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "no-reply@taller.local"
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None
    # Carpeta de archivos subidos (fotos de talleres). Por defecto backend/uploads, fuera del control de versiones.
    uploads_dir: str | None = None
    # Orígenes adicionales permitidos por CORS, separados por comas (p. ej. la dirección pública del frontend). Vacío = sólo localhost.
    cors_origins: str = ""

    @property
    def origenes_extra(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
