# Operación y recuperación

## Piloto aislado en Render

`render-pilot.yaml` define el piloto desde `development`. Incluye una web, PostgreSQL con acceso externo deshabilitado y una tarea de cierre cada minuto. El predespliegue aplica migraciones y carga 19 cuentas ficticias, tres grupos y seis exámenes. La carga se puede repetir y conserva las cuentas y exámenes existentes. Este archivo se usa para un Blueprint separado del servicio y la base de producción.

Render genera `PILOT_ACCOUNT_SECRET` para ese entorno. El operador autorizado puede leerla en el panel de entorno de la web y generar un archivo privado con las contraseñas mediante este comando. La clave se introduce en el prompt oculto y el archivo se guarda con permisos 0600.

```sh
python backend/pilot_credentials.py .venv/credenciales-piloto-render.txt
```

Conserva la clave de este piloto. Cambiarla en Render no cambia las contraseñas ya cargadas. Distribuye cada contraseña únicamente al titular de la cuenta correspondiente.

`render-pilot-free.yaml` es la variante gratuita. La web ejecuta las migraciones y el cierre de exámenes al arrancar, y revisa vencimientos cada 30 segundos mientras está activa. Render suspende la web por inactividad, por lo que los intentos pendientes se procesan al volver a arrancar. PostgreSQL gratuito de Render caduca a los 30 días. [Límites de Render](https://render.com/docs/free)

`render.yaml` describe un servicio de staging en `development`, con despliegues automáticos y entornos de vista previa desactivados. Render genera la clave de sesión. En una futura puesta en marcha autorizada, configura una conexión privada a PostgreSQL de staging mediante `DATABASE_URL` y verifica la cuenta, la región, el plan y la separación del entorno. [Especificación de Render](https://render.com/docs/blueprint-spec)

Antes de iniciar una versión, revisa el plan de migración, verifica el respaldo y ejecuta `flask --app backend/run.py db upgrade` como tarea separada y autorizada contra el entorno previsto. El proceso Gunicorn solo sirve HTTP. Comprueba `/health`, inicio de sesión, permisos, propiedad de grupos y conectividad de base de datos. Comprueba los encabezados del proxy de staging y ajusta `TRUSTED_PROXY_HOPS` al número de saltos controlados y verificados. Con el valor inicial cero el limitador puede agrupar clientes por dirección del proxy.

Ejecuta el cierre automático en un proceso supervisado junto al servicio web y con las variables del mismo entorno. Comprueba su estado y configura el reinicio ante fallos.

```sh
.venv/bin/python -m flask --app backend/run.py close-expired-exams --watch --interval 15
```

Sin `--watch`, el comando procesa los intentos vencidos y termina. Se puede repetir tras una interrupción. PostgreSQL evita que dos procesos cierren simultáneamente el mismo intento. El Blueprint actual define el servicio web de staging. El proceso de cierre aún debe configurarse allí antes de un piloto.

## Saturación de tráfico durante un examen

Render proporciona mitigación DDoS en el borde. SecureExam rechaza ráfagas antes de consultar PostgreSQL mediante cupos por proceso para tráfico anónimo, login, sesiones, consultas costosas, inicio de examen, autoguardado y entrega. Una solicitud anónima a una URL de examen consume únicamente el cupo anónimo. Los cupos por cuenta se comparten entre procesos a través de PostgreSQL. Las respuestas limitadas incluyen HTTP 429 y `Retry-After`. [Protección DDoS de Render](https://render.com/docs/ddos-protection)

Vigila latencia, HTTP 429 y 5xx por ruta, conexiones a PostgreSQL y los eventos `traffic.worker_rate_limited`. El evento se limita a una emisión por categoría y proceso cada minuto. Antes del piloto, configura alertas en el entorno autorizado y valida el número de saltos de proxy para el límite de inicio de sesión por IP. Los cupos por cuenta preservan el acceso de personas distintas en una red institucional compartida. Calibra los umbrales con carga normal en un entorno aislado. [Política de pruebas de Render](https://render.com/docs/penetration-testing)

Si la interrupción afecta a un examen todavía abierto, un operador autorizado puede ampliar el plazo de los intentos vigentes. Confirma primero el entorno y el ID del examen. El navegador consulta el plazo actualizado al llegar al límite que conocía.

```sh
.venv/bin/python -m flask --app backend/run.py extend-exam-deadline ID_EXAMEN --minutes 10
```

El comando deja intactos los intentos vencidos o entregados y registra el ID, los minutos y la cantidad de intentos afectados. Si el examen ya cerró, revisa las entregas guardadas antes de decidir una reprogramación institucional.

Ante una incidencia de aplicación, fija la revisión anterior solo si su esquema sigue siendo compatible. Si la incidencia afecta a datos, restaura un respaldo validado a una instancia aislada, comprueba la revisión Alembic y la integridad de tablas y relaciones, y autoriza el cambio de conexión antes de conmutar tráfico. Conserva la instancia original para diagnóstico y recuperación. Los retrocesos Alembic que eliminan tablas requieren una decisión explícita y respaldo verificado.
