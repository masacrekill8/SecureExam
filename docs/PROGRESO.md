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

## 2026-12-07 — Paneles conectados a PostgreSQL

- Administración muestra cuentas, grupos activos y exámenes publicados a partir de consultas SQLAlchemy. Docencia muestra exámenes propios, banco de preguntas y entregas registradas. El formulario docente guarda borradores con validación y CSRF.
- El portal estudiantil consulta asignaciones directas y por membresía activa a un grupo del profesor titular. Las instrucciones aplican el mismo filtro y el historial se limita a entregas propias. Las notas se muestran cuando hay fecha de calificación.
- Diez pruebas de integración pasaron en PostgreSQL 18 aislado. Cubren creación y lectura del borrador, validación del formulario, CSRF, aislamiento entre profesores y estudiantes, y visibilidad de asignaciones y resultados. Durante la implementación se corrigió un import de WTForms que impedía cargar la aplicación.
- Chromium verificó el alta de un borrador desde el panel docente y su persistencia al recargar la página.

## 2026-12-07 — Aplicación de exámenes

- El docente crea preguntas de opción múltiple o abiertas, añade los reactivos al borrador y publica para un grupo activo propio. El alumno inscrito inicia o recupera su único intento.
- El navegador guarda cambios periódicamente y conserva los pendientes en memoria mientras la pestaña sigue abierta. PostgreSQL conserva las respuestas confirmadas. Flask valida el plazo y la propiedad en cada guardado y procesa la entrega una sola vez. Una entrega posterior al plazo toma únicamente las respuestas guardadas antes del vencimiento.
- La opción múltiple se califica al entregar. Un docente titular puede puntuar las respuestas abiertas y publicar la nota total y retroalimentación. El historial muestra la nota a su estudiante.
- Doce pruebas pasaron en PostgreSQL 18 aislado. El recorrido cubre acceso ajeno, recarga, reautenticación, rechazo de guardado al vencer el plazo, entrega repetida y calificación automática y manual. Chromium verificó publicación, recuperación de conexión, persistencia al recargar, entrega y consulta de la nota automática.

## 2026-12-07 — Cierre automático y seguimiento

- El comando `close-expired-exams --watch` entrega los intentos vencidos aunque el alumno cierre la pestaña. Usa el primer vencimiento entre el plazo del intento y el cierre del examen, conserva las respuestas guardadas y aplica las mismas reglas de calificación que la entrega manual.
- El tablero docente presenta los estados sin iniciar, en curso, pendiente de calificación y calificado. El CSV incluye matrícula, fecha de entrega y puntaje publicado. Ambos quedan restringidos al docente titular.
- Trece pruebas pasaron en PostgreSQL 18 aislado. Se verificaron el cierre sin navegador, la espera de intentos vigentes, el salto de filas bloqueadas, la repetición segura del comando, el control de acceso y la neutralización de fórmulas en el CSV.
- Un ensayo con el proceso continuo cerró por sí solo un intento al vencer. La vista previa local ejecuta el proceso cada 15 segundos.

## 2026-12-07 — Mitigación de saturación HTTP

- Se añadieron cupos separados por categoría y por cuenta. El tráfico sin sesión no consume los cupos de autoguardado ni entrega. Se devuelve HTTP 429 con `Retry-After` y los avisos de saturación se registran con frecuencia acotada.
- El navegador aplica espera progresiva al reintentar guardados y consulta el plazo del servidor al vencer su temporizador. Un operador puede ampliar los intentos vigentes desde la CLI durante una incidencia.
- La primera ejecución mostró que el cupo general de login intervenía en la prueba aislada del límite por IP. Se separó la configuración de esas pruebas y se añadió una prueba específica de saturación. Las 16 pruebas pasaron en PostgreSQL aislado.
- Chromium confirmó que el flujo completo conserva el autoguardado, se recupera tras una desconexión y permite entregar y ver la nota.
- Quedan por configurar las alertas en staging, confirmar el proxy y calibrar los cupos bajo carga normal de un grupo completo.

## 2026-12-07 — Piloto reproducible

- El Blueprint del piloto define recursos separados en Render. El script carga cuentas, inscripciones y exámenes ficticios en una base vacía y aislada. Cada entorno genera sus propias contraseñas a partir de una clave privada.
- Se aplicaron las migraciones y se ejecutó la carga dos veces en PostgreSQL aislado. Quedaron un administrador, tres profesores, quince estudiantes, tres exámenes publicados y tres borradores. Se comprobó el comando de cierre y pasaron las 16 pruebas de integración.
- El servicio y la base de Render existentes se conservaron. Render creó el registro del Blueprint separado, pero rechazó la planificación con `need_payment_info` para la web, la base y el cron. El despliegue queda pendiente del método de pago y de la aprobación del plan.
- Se preparó una variante gratuita con un solo servicio web y PostgreSQL. Se verificó su arranque en PostgreSQL local aislado, la carga de 19 cuentas y seis exámenes, y la respuesta de salud. Antes de reemplazar la instancia actual se requiere un respaldo verificado.

## Publicación del piloto gratuito en Render

- Se exportó la base de la versión anterior y se restauró una copia local aislada. Se verificó que coincidieran todas las filas de usuarios, roles y Alembic. La restauración local requirió omitir una opción de catálogo de la versión original. El archivo original se conservó.
- Se retiró la instancia anterior tras verificar el respaldo y se aplicó el Blueprint gratuito desde el commit `a009841` de `development`. Se verificaron el endpoint de salud y el inicio de sesión de administrador, profesor y estudiante. Las credenciales generadas y el respaldo tienen acceso local restringido. [Piloto publicado](https://secureexam-piloto-gratis-lhqf.onrender.com/login)

## Perfiles ficticios y señales de integridad

- El piloto incluye 19 perfiles con nombres ficticios. La inicialización actualiza únicamente las etiquetas predeterminadas y conserva contraseñas, ediciones manuales, exámenes e intentos.
- Los intentos activos se pueden cancelar por pérdida de visibilidad o por patrones repetidos de movimientos bruscos del ratón. El servidor verifica la propiedad, conserva las respuestas guardadas y registra el motivo sin almacenar coordenadas. Estudiante y profesor ven el estado cancelado.
- Las señales dependen del navegador y pueden producir falsos positivos. La cancelación se confirma en el servidor cuando recibe el aviso. La sala vuelve a intentar enviarlo mientras la pestaña está abierta.
- Pasaron 18 pruebas de integración. Chromium reprodujo ambos motivos de cancelación y verificó también que una recarga normal conserva las respuestas guardadas.

## Manuales de usuario

- Se publicaron tres guías en PDF con pasos numerados, capturas de SecureExam con datos ficticios e índices navegables. Se verificaron la apertura, el texto, las capturas y los enlaces en cada archivo.

## Pendientes de producto

1. Completar la edición y reutilización de preguntas del banco y la gestión de asignaciones múltiples desde la interfaz.
2. Configurar el proceso de cierre automático en staging, ampliar reportes y ensayar carga simultánea de un grupo completo.
3. Validar accesibilidad, retención de eventos y restauración. Verificar el entorno de staging antes de considerar producción.
