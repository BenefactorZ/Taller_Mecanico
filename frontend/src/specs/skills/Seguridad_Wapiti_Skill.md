---
name: Seguridad y revisión con Wapiti
description: Reglas de seguridad que se revisan en cada cambio del Taller Mecánico y cuándo y cómo verificarlas con Wapiti.
version: 1.0.0
language: es
---

# Guía de seguridad y revisión con Wapiti

## Cuándo aplicarla
En **toda** solicitud que cambie código o configuración. Si el cambio no toca nada de la lista, se indica en la entrega: «Revisión de seguridad: no aplica» y por qué.

## Reglas que ningún cambio puede romper

| Tema | Regla | Dónde vive |
| --- | --- | --- |
| Cabeceras de la API | Toda respuesta lleva `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Strict-Transport-Security` y `Content-Security-Policy`; `/api/` usa `Cache-Control: no-store`. | `backend/app/cabeceras.py` |
| Cabeceras del frontend | Un origen externo nuevo (fuentes, scripts, imágenes, API) se declara en la CSP. No usar `unsafe-eval` ni `unsafe-inline` en `script-src`. | `frontend/vite.config.ts` |
| Documentación | `/docs`, `/redoc` y `/openapi.json` apagados salvo `ENABLE_API_DOCS=true` en desarrollo. Las pruebas usan `scripts/exportar_openapi.py`. | `backend/app/main.py` |
| Límite de intentos | Todo endpoint que compruebe una contraseña, un código o un secreto aparta el intento con `consumir()` **antes** de verificar y responde igual exista o no la cuenta. | `backend/app/limites.py` |
| Sesiones | Todo cambio de contraseña o de credenciales sube `session_version`. Los endpoints protegidos dependen de `current_user` o `requiere(...)`. | `backend/app/security.py` |
| Duración del token | 30 minutos por defecto (`ACCESS_TOKEN_MINUTES`, de 5 a 240). Se sube sólo para pruebas y se regresa. | `backend/app/config.py` |
| Entradas y consultas | Validación con Pydantic; consultas con SQLAlchemy y parámetros, nunca armando SQL con texto del usuario. | todo el backend |
| Frontend | No usar `v-html` ni `innerHTML` con datos; no guardar secretos en el código ni en la compilación. | `frontend/src` |
| Secretos y evidencias | No publicar `.env`, tokens, ni reportes o capturas sin tapar el token. | todo el repositorio |

## Revisión en cada cambio

1. Marcar qué reglas de la tabla toca el cambio.
2. Ejecutar `python tests/e2e_seguridad.py` (desde `backend/`) si cambia el backend, y `npm run build` si cambia el frontend.
3. Decidir si hay que repetir Wapiti:

| Cambio | Pruebas de Wapiti a repetir |
| --- | --- |
| Endpoint nuevo o modificado | B y C |
| Autenticación, roles o permisos | C y E |
| Cabeceras, documentación, CORS o publicación | A y F |
| Archivos estáticos o forma de servir el frontend | D |

4. En la entrega indicar: qué se revisó, qué pruebas se corrieron y cuáles quedan **pendientes**. No declarar «seguro» algo que no se probó.

Wapiti **no se ejecuta sin permiso**: ataca la aplicación y puede modificar datos. Requiere que la persona usuaria lo pida, un respaldo de la base y datos ficticios, y sólo contra esta aplicación.

## Cómo ejecutar
```powershell
pwsh -ExecutionPolicy Bypass -File C:\herramientas\pruebas_wapiti.ps1 -API http://127.0.0.1:8000
```
El script vive fuera del repositorio. Pruebas: A pasiva, B ataques sin sesión, C con sesión, D rutas ocultas, E control por rol, F cabeceras y documentación.

Antes de la prueba C: `ACCESS_TOKEN_MINUTES=180`, reiniciar la API y regresarlo a 30 al terminar.

## Cómo interpretar un hallazgo
Un hallazgo es una sospecha hasta confirmarlo:

1. Cruzar la petición del reporte con el registro de la API (guardar un archivo de registro distinto por corrida).
2. Leer el código que atiende la ruta.
3. Repetirlo en local; si sólo ocurre por el túnel, es probable que lo cause la red o el intermediario.
4. Clasificar: real, falso positivo o externo, y anotarlo en `docs/seguridad_wapiti.md` con su evidencia.
5. Un módulo que falla o se omite se reporta como **no ejecutado**.

Falsos positivos y hallazgos externos ya conocidos: ver `docs/seguridad_wapiti.md`.
