---
name: Python FastAPI Best Practices
description: Guía técnica para diseñar, implementar y validar servicios con FastAPI y Python.
version: 1.0.0
language: es
---

# Guía de buenas prácticas para Python y FastAPI

## Objetivo
Garantizar desarrollo de módulos FastAPI escalables, mantenibles, seguros y eficientes.

## Principios Obligatorios
- Clean Architecture
- SOLID
- DRY
- KISS
- Separation of Concerns
- Type Hints obligatorios
- Validación mediante Pydantic
- Síncrono por ahora (def + SQLAlchemy); async solo si se migra todo el acceso a datos
- Repository Pattern para acceso a datos                
- Unit Of Work para transacciones complejas

## Estructura de Proyecto
```text
Taller_Mecanico/
├── .archify/
├── .chicory/
├── .claude/
├── analisis/
├── backend/
│   ├── app/
│   │   ├── customers/
│   │   ├── talleres/
│   │   ├── vehiculos/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py     # DTOs
│   │   ├── security.py    # Argon2 y JWT
│   │   ├── permisos.py
│   │   ├── migraciones.py # solo aditivas
│   │   ├── catalogos.py
│   │   └── *_api.py       # empleados, roles, cuentas
│   ├── tests/
│   ├── scripts/
│   ├── uploads/
│   └── data/
├── docs/
├── frontend/
├── tools/
├── .gitignore
└── README.md
```

## Reglas FastAPI
### Endpoints
- Máximo una responsabilidad.
- No lógica de negocio en controllers.
- Toda lógica en services.

### Dependency Injection
- Utilizar Depends.
- Evitar instanciaciones directas.

### Validación
- Utilizar Pydantic.
- Validar entrada y salida.

## Base de Datos
### Reglas
- Prohibido SELECT *.
- Consultar únicamente columnas necesarias.
- Utilizar índices apropiados.
- Implementar paginación.
- Evitar N+1 Queries.
- Utilizar eager loading cuando corresponda.

### SQLAlchemy
- Usar sesiones controladas.
- Reutilizar conexiones.
- Implementar repository pattern.

### Optimización
- Revisar explain plans.
- Minimizar round trips.
- Batch operations para inserciones masivas.

## Seguridad
- JWT.
- Gestión segura de secretos.
- Variables de entorno.
- Validación de permisos.
- Sanitización de entradas.
- Límite de intentos (`app/limites.py`) en todo endpoint que verifique contraseñas, códigos o secretos.
- Subir `session_version` al cambiar credenciales; el cierre de sesión invalida los tokens en el servidor.
- Token de 30 minutos por defecto (`ACCESS_TOKEN_MINUTES`).
- Cabeceras de seguridad en todas las respuestas (`app/cabeceras.py`).
- Documentación de la API apagada salvo `ENABLE_API_DOCS=true` en desarrollo.
- Revisar cada cambio con la [guía de seguridad y Wapiti](Seguridad_Wapiti_Skill.md).

## Logging
- Logging estructurado.
- Correlation Id.
- Auditoría de errores.

## Testing
### Cobertura mínima
- Unit Tests: 80%
- Integration Tests
- API Tests

## Convenciones IA
Cuando una IA genere código:
1. Analizar requerimiento.
2. Diseñar arquitectura.
3. Crear DTOs.
4. Crear servicios.
5. Crear repositorios.
6. Crear endpoints.
7. Crear pruebas.
8. Revisar rendimiento.
9. Revisar seguridad.
10. Entregar resultado final.

## Checklist
- [ ] SOLID
- [ ] Clean Architecture
- [ ] Validación
- [ ] Logging
- [ ] Testing
- [ ] Seguridad
- [ ] Optimización SQL
- [ ] Documentación
