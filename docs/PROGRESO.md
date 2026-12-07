# Progreso

## 2026-12-07

- Se auditó la rama local y sus diferencias con GitHub. [Hallazgos](AUDITORIA.md)
- Se integró la API de grupos y membresías. Se activó la matriz de roles de solo lectura sobre el catálogo real.
- Se conectó la vista docente «Mis grupos» con el alta, edición y gestión de inscripciones. La búsqueda envía el criterio en JSON. Chromium verificó el flujo con una ventana estrecha contra PostgreSQL temporal.
- El login usa un límite compartido por PostgreSQL. Se añadieron cabeceras de seguridad, respuestas CSRF coherentes y registros de seguridad. La edición de usuarios serializa cambios que afectan al acceso de administradores.
- Se prepararon documentación, CI y un Blueprint para staging con despliegue automático desactivado. El Blueprint pasó el esquema JSON público. La ejecución en GitHub Actions y el comportamiento del proxy en Render están pendientes de verificación.
- PostgreSQL 18 aislado verificó la creación desde cero y la actualización desde la primera migración. El registro centinela se conservó y `flask db check` no encontró operaciones nuevas. CI está configurada con PostgreSQL 17, la versión de Compose.

## 2026-12-07 — Revocación de sesiones

- El cierre de sesión revoca su identificador en PostgreSQL. La desactivación y los cambios de rol revocan todas las sesiones de la cuenta. Reactivar una cuenta requiere iniciar sesión de nuevo.
- Las sesiones autenticadas vencen a los 30 minutos desde su emisión. Al aplicar esta versión, las cookies antiguas deberán autenticarse de nuevo. PostgreSQL guarda únicamente la huella del identificador.
- Siete pruebas de integración pasaron en PostgreSQL 18 aislado, incluidos la revocación tras el cierre de sesión y el acceso tras reactivar una cuenta. Alembic aplicó la migración incremental y `flask db check` no detectó diferencias con los modelos. Ruff pasó.
- Queda definir la retención de registros de sesiones y probar la política en staging.

## 2026-12-07 — Límites a la administración delegada

- Una prueba con un rol delegado recibió HTTP 201 al intentar asignar el rol administrador. Se corrigió la autorización de altas y ediciones para limitar las operaciones al alcance del operador y exigir `roles.manage` al asignar un rol.
- Una ejecución intermedia detectó un error de preparación en el test de regresión. Se corrigió y las ocho pruebas pasaron en una base PostgreSQL 18 limpia y en la base actualizada. Ruff y `pip-audit` finalizaron sin hallazgos.
- GitHub Actions verificó la revisión publicada `535ef0f` con PostgreSQL 17, pytest, Ruff, auditoría de dependencias y detección de secretos. [Ejecución de CI](https://github.com/masacrekill8/SecureExam/actions/runs/47937474293)

## Pendientes de producto

1. Completar banco de preguntas, exámenes y asignaciones. Conectar los indicadores del panel docente a datos reales.
2. Implementar intentos con plazo de servidor, autoguardado, entrega idempotente, calificación y reportes.
3. Sustituir datos de muestra en los paneles y revisar navegación, accesibilidad y pruebas en navegador.
4. Validar invariantes académicos, respuesta a fallos, retención de eventos y restauración. Verificar el entorno de staging antes de considerar producción.
