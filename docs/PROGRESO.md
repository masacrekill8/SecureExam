# Progreso

## 2026-12-07

- Se auditó la rama local y sus diferencias con GitHub. [Hallazgos](AUDITORIA.md)
- Se integró la API de grupos y membresías. Se activó la matriz de roles de solo lectura sobre el catálogo real.
- Se conectó la vista docente «Mis grupos» con el alta, edición y gestión de inscripciones. La búsqueda envía el criterio en JSON. Chromium verificó el flujo con una ventana estrecha contra PostgreSQL temporal.
- El login usa un límite compartido por PostgreSQL. Se añadieron cabeceras de seguridad, respuestas CSRF coherentes y registros de seguridad. La edición de usuarios serializa cambios que afectan al acceso de administradores.
- Se prepararon documentación, CI y un Blueprint para staging con despliegue automático desactivado. El Blueprint pasó el esquema JSON público. La ejecución en GitHub Actions y el comportamiento del proxy en Render están pendientes de verificación.
- PostgreSQL 18 aislado verificó la creación desde cero y la actualización desde la primera migración. El registro centinela se conservó y `flask db check` no encontró operaciones nuevas. CI está configurada con PostgreSQL 17, la versión de Compose.

## Pendientes de producto

1. Completar banco de preguntas, exámenes y asignaciones. Conectar los indicadores del panel docente a datos reales.
2. Implementar intentos con plazo de servidor, autoguardado, entrega idempotente, calificación y reportes.
3. Sustituir datos de muestra en los paneles y revisar navegación, accesibilidad y pruebas en navegador.
4. Validar invariantes académicos, respuesta a fallos, retención de eventos y restauración. Verificar el entorno de staging antes de considerar producción.
