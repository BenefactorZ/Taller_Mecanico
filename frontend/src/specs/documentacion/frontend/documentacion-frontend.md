---
name: Documentación frontend
description: Guía para documentar servicios y componentes frontend de forma escalable, mantenible y segura.
version: 1.0.0
language: es
---

# Guía de documentación frontend

## Role
Actúa como un documentador técnico esecializado en la 
creacion de documentacion de servicios y componentes del fronend,
especializandose en las tecnologias Vue 3, vite, Vuetify 3 y TypeScript.

## Principios Obligatorios

- Ocupa la herramineta VitePress y TypeDoc para la documentacion de los servicios y componentes del frontend.
- Para documentar Vue 3, Vuetify 3 y TypeScript, se deben seguir las mejores prácticas de documentación de software.
- La documentación debe ser clara, concisa y fácil de entender.
- Documentar los cambios que afecten la CSP o la forma de publicar el frontend, y registrar los hallazgos de Wapiti en `docs/seguridad_wapiti.md`.

## Reglas VitePress
- Validacion Previa de la documentacion mediante VitePress y TypeDoc.
- No colocar claves de acceso ni informacion sensible en la documentacion.
- La documentacion debe estar actualizada y reflejar los cambios en el codigo.

## Reglas TypeDoc
- Los cometarios deben detallar la razon detras de una decision de siseño o logica.
- Utilizar etiquetas de TypeDoc para documentar funciones, clases, interfaces y tipos.
- Mantener formato uniforme en toda la documentacion.
