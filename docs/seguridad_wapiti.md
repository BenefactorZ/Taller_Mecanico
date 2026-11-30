# Seguridad: hallazgos de Wapiti y correcciones

Pruebas con Wapiti 3.3.2 sobre la aplicación publicada con túneles temporales de Cloudflare (noviembre de 2026), con datos ficticios.
Las correcciones se aplicaron el 30 de noviembre de 2026. Las reglas para mantenerlas están en
[la guía de seguridad](../frontend/src/specs/skills/Seguridad_Wapiti_Skill.md).

## Hallazgos de Wapiti

| Hallazgo | Veredicto | Estado |
| --- | --- | --- |
| Faltan `X-Frame-Options`, `X-Content-Type-Options`, `Strict-Transport-Security` | Real | Corregido en API y frontend |
| Faltan `Content-Security-Policy` y `Referrer-Policy` (prueba F) | Real | Corregido en API y frontend |
| `/docs` visible | Real al publicar | Corregido: apagado por defecto (`ENABLE_API_DOCS`) |
| Uvicorn identificado (prueba local) | Informativo | Arrancar con `--no-server-header` |
| Métodos HTTP «interesantes» (`OPTIONS` responde 405) | Informativo | Sin cambio |
| `/robots.txt` | Probablemente de Cloudflare: la API no define esa ruta | Documentado |
| `/cdn-cgi/trace` | Externo: es de Cloudflare | No se corrige en el código |
| Htaccess Bypass (403 → 501 con el método `ABC`) | Falso positivo: respondía Cloudflare | Documentado |
| Inyección SQL en `telefono` (`POST /api/customers`) | Falso positivo: el formato se rechaza antes de consultar la base | Documentado |
| Errores 500 en vehículos, empleados, talleres y clientes | No aparecían en el registro revisado del 25 de noviembre; probable intermediario | Repetir en local |
| Más de 2 000 rutas en el frontend (2 221 de 2 224 terminaban en `.html`) | Falso positivo: `serve` redirigía los `.html` | Corregido con `cleanUrls: false`; el 30 de noviembre la prueba D en local no reportó rutas |
| «Unencrypted Channels» al probar en `http://127.0.0.1` | Esperado en local | Publicar sólo por HTTPS |
| Módulo `htp` | No ejecutado: falta su base de datos externa | El script lo omite y lo avisa |

## Debilidades encontradas al revisar el código (Wapiti no las reportó)

| Debilidad | Corrección | Estado |
| --- | --- | --- |
| Código de recuperación con intentos ilimitados | 5 fallos por código; 3 códigos por cuenta y 20 por dirección cada 15 minutos; sólo vale el último | Corregido |
| Inicio de sesión sin límite | 5 fallos por cuenta y 30 por dirección; bloqueo de 15 minutos (respuesta 429) | Corregido |
| El token seguía válido tras cambiar la contraseña o cerrar sesión | `session_version` en usuario y token; `POST /api/auth/logout` | Corregido |
| Token de 60 minutos | 30 minutos por defecto | Corregido |
| Token legible por scripts (`sessionStorage`) | Cookie `HttpOnly` con protección CSRF | **Pendiente** |
| Registro público sin límite | Limitar altas por dirección | **Pendiente** |

## Verificación de las correcciones (30 de noviembre de 2026, en local y con base desechable)
- `python tests/e2e_seguridad.py`: 44 comprobaciones correctas, junto con las otras siete pruebas del backend.
- Wapiti `passive,methods,csrf` sobre 55 rutas: sin avisos de cabeceras; sólo «Unencrypted Channels» (HTTP local) y métodos HTTP.
- Wapiti `buster` sobre el frontend servido con `serve`: sin rutas reportadas.
- **Pendiente:** repetir las pruebas B y C, repetirlo todo por el túnel y comprobar la migración sobre SQL Server.

## Efectos a tener en cuenta
- El bloqueo por cuenta permite que alguien bloquee a propósito una cuenta ajena durante 15 minutos (o agote sus pedidos de código). Quien controle el correo puede cambiar la contraseña, lo que quita el bloqueo del inicio de sesión.
- Cerrar sesión cierra **todas** las sesiones de la cuenta.
- Al aplicar esta versión, todas las sesiones abiertas dejan de valer y hay que volver a ingresar.
- El límite por dirección depende de que el proxy sea local (cloudflared): uvicorn sólo confía en `X-Forwarded-For` de `127.0.0.1`.

## Aplicar en un entorno existente
1. Respaldar la base de datos.
2. Reiniciar la API: agrega `users.session_version`, `password_reset_codes.attempts` y la tabla `limites_intentos` sin borrar datos.
3. Compilar el frontend con `VITE_API_URL` y servirlo con `npx serve -s dist`.

## Datos de pruebas anteriores
Wapiti puede crear registros al atacar (por ejemplo, la cuenta `wapiti2021@mailinator.com` por el registro público). Revisar usuarios y datos, o restaurar el respaldo.
