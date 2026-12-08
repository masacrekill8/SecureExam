# Operación y recuperación

`render.yaml` describe un servicio de staging en `development`, con despliegues automáticos y entornos de vista previa desactivados. Render genera la clave de sesión. En una futura puesta en marcha autorizada, configura una conexión privada a PostgreSQL de staging mediante `DATABASE_URL` y verifica la cuenta, la región, el plan y la separación del entorno. [Especificación de Render](https://render.com/docs/blueprint-spec)

Antes de iniciar una versión, revisa el plan de migración, verifica el respaldo y ejecuta `flask --app backend/run.py db upgrade` como tarea separada y autorizada contra el entorno previsto. El proceso Gunicorn solo sirve HTTP. Comprueba `/health`, inicio de sesión, permisos, propiedad de grupos y conectividad de base de datos. Comprueba los encabezados del proxy de staging y ajusta `TRUSTED_PROXY_HOPS` al número de saltos controlados y verificados. Con el valor inicial cero el limitador puede agrupar clientes por dirección del proxy.

Ejecuta el cierre automático en un proceso supervisado junto al servicio web y con las variables del mismo entorno. Comprueba su estado y configura el reinicio ante fallos.

```sh
.venv/bin/python -m flask --app backend/run.py close-expired-exams --watch --interval 15
```

Sin `--watch`, el comando procesa los intentos vencidos y termina. Se puede repetir tras una interrupción. PostgreSQL evita que dos procesos cierren simultáneamente el mismo intento. El Blueprint actual define el servicio web de staging. El proceso de cierre aún debe configurarse allí antes de un piloto.

Ante una incidencia de aplicación, fija la revisión anterior solo si su esquema sigue siendo compatible. Si la incidencia afecta a datos, restaura un respaldo validado a una instancia aislada, comprueba la revisión Alembic y la integridad de tablas y relaciones, y autoriza el cambio de conexión antes de conmutar tráfico. Conserva la instancia original para diagnóstico y recuperación. Los retrocesos Alembic que eliminan tablas requieren una decisión explícita y respaldo verificado.
