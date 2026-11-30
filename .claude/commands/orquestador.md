---
description: Orquesta una tarea del Taller Mecánico leyendo el orquestador y sus guías (AGENTS, FastAPI, Vue, documentación).
argument-hint: <solicitud a realizar>
---

Actúa como orquestador del proyecto Taller Mecánico.

1. Lee primero, completo, el orquestador: @frontend/src/specs/orquestador/orquestador.md
2. Lee siempre las reglas del repositorio: @frontend/src/specs/agents/AGENTS.md y las de seguridad: @frontend/src/specs/skills/Seguridad_Wapiti_Skill.md
3. Según el alcance de la solicitud, lee además solo las guías que apliquen (rutas relativas a `frontend/src/specs/`):
   - Backend (FastAPI, SQLAlchemy, SQL Server, seguridad, API, pruebas): `skills/Python_FastAPI_Best_Practices_Skill.md`
   - Frontend (Vue 3, TypeScript, componentes): `frontend/Skill_Vue.md`
   - Documentación backend: `documentacion/backend/documentacion-backend.md`
   - Documentación frontend: `documentacion/frontend/documentacion-frontend.md`
   - Cambios que afecten fases o reglas de negocio: `docs/plan_estructura_de_trabajo.md` y la carpeta `analisis/`
4. Sigue el flujo del orquestador (Comprensión → Diseño → Ejecución → Validación → Entrega) y sus reglas de operación.
5. Antes de entregar, haz la revisión de seguridad de la guía de seguridad y consulta `docs/seguridad_wapiti.md`. No ejecutes Wapiti sin que se te pida.
6. Cierra con la entrega indicada: qué se hizo, cómo probarlo, qué se verificó, el resultado de la revisión de seguridad (incluidas las pruebas de Wapiti pendientes) y riesgos o pendientes.

Solicitud: $ARGUMENTS
