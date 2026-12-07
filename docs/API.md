# Arquitectura y API

`backend/run.py` carga el entorno y crea la aplicación. Flask registra blueprints de autenticación, paneles, administración y grupos. Las vistas Jinja consumen JSON con JavaScript del mismo origen. SQLAlchemy valida y persiste modelos. Alembic controla la evolución de PostgreSQL bajo `database/migrations`.

El cliente obtiene `csrf_token` con `GET /api/auth/csrf` y lo envía en `X-CSRFToken` para mutaciones, incluido el inicio de sesión. Debe conservar la cookie y adoptar el token nuevo entregado por el inicio de sesión. Las mutaciones reciben objetos JSON salvo el cierre de sesión y la baja de miembros, que también aceptan una solicitud sin cuerpo.

| Método y ruta | Acceso y datos |
| --- | --- |
| GET `/health` | Comprueba que el proceso Flask responde |
| GET `/api/auth/csrf` | Solicitud pública que inicia o reutiliza una sesión CSRF |
| POST `/api/auth/login` | `email` y `password` |
| POST `/api/auth/logout` | Sesión autenticada |
| GET `/api/auth/me` | Perfil de la sesión autenticada |
| GET `/api/admin/roles` | `roles.read` |
| GET, POST `/api/admin/users` | `users.read` o `users.create`. Alta con `name`, `email`, `password` y `role_id` |
| PATCH `/api/admin/users/{id}` | `users.update`. Campos `name`, `email`, `role_id` e `is_active` |
| GET, POST `/api/groups` | `groups.read` o `groups.manage`. Alta con `name`, `code` y `subject` opcional. Un administrador aporta `teacher_id` |
| GET, PATCH `/api/groups/{id}` | `groups.read` o `groups.manage`. El detalle incluye miembros activos. La edición admite `name`, `code`, `subject` e `is_active` |
| GET `/api/students?q=...` | `students.read`. El profesor debe buscar por al menos tres caracteres |
| POST `/api/students/search` | `students.read`. Recibe `q` en JSON para mantener el criterio de búsqueda fuera de la URL |
| POST `/api/groups/{id}/students` | `students.manage`. Recibe `student_id` |
| DELETE `/api/groups/{id}/students/{student_id}` | `students.manage`. Desactiva la inscripción |

Los profesores solo administran grupos propios. Un grupo ajeno y uno inexistente devuelven 404. Los errores de API usan `error`, 401 para sesión ausente, 403 para falta de permisos, 400 con `code: csrf_invalid` para CSRF, 409 para conflictos y 429 con `Retry-After` para el límite de inicio de sesión.

Las altas y los cambios de rol requieren también `roles.manage`. El operador solo puede asignar o gestionar roles cuyos permisos estén incluidos en los suyos. La gestión de cuentas administradoras se reserva al rol administrador. El cambio de rol y la desactivación revocan las sesiones de la cuenta.
