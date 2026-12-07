# Auditoría inicial de SecureExam

7 de diciembre de 2026. El punto de partida local fue `development` en `a98913b`. GitHub publicó una única rama, `main`, en esa misma revisión. El árbol de trabajo incluía cambios en usuarios, roles, permisos, grupos y dos migraciones sin versionar. También había respaldos y un archivo temporal del editor. La auditoría preservó los archivos locales y dejó los respaldos nuevos fuera del conjunto de publicación.

## Módulos y arquitectura

| Área | Estado observado |
| --- | --- |
| Flask | Fábrica con SQLAlchemy, Flask-Migrate y CSRF. Autenticación y pantallas iniciales por rol. La API local de grupos necesitaba registrarse en la fábrica |
| Administración | Operaciones de usuarios y permisos en desarrollo local. La vista de roles mostraba una matriz simulada y los ajustes carecen de persistencia |
| Profesor | El repositorio contiene interfaces de grupos, banco, creación de exámenes y revisión. La API de grupos tiene filtros de propiedad. Asignaciones, banco y calificación carecen de rutas de servidor |
| Estudiante | Panel básico con contenido de muestra. El flujo de examen carece de APIs para iniciar, guardar, entregar y consultar resultados. El temporizador y la detección de incidentes funcionan en el navegador |
| PostgreSQL | Modelos y migraciones para roles, usuarios, permisos, grupos, membresías, preguntas, opciones, exámenes, asignaciones, intentos y respuestas. Compose publica PostgreSQL solo en loopback |
| Operación | Compose define el contenedor de base de datos. Gunicorn está fijado en dependencias. Al inicio faltaban README, CI, ejemplo de entorno y Blueprint |

## Riesgos prioritarios

1. **Control de acceso.** Las rutas por identificador deben aplicar controles de propiedad en cada acceso, incluidos los futuros endpoints de intentos y resultados. Se verificó el aislamiento por profesor y se restringió la consulta de estudiantes sin búsqueda. Queda definir la política institucional de visibilidad del directorio.
2. **Autenticación.** Faltaba un límite de intentos compartido. Se añadió un contador PostgreSQL por dirección y por combinación dirección-correo. La ventana fija dura 15 minutos. Los umbrales son 60 solicitudes por dirección y 8 por combinación. Una red compartida puede alcanzar el umbral agregado. Quedan por definir la retención de contadores, el ajuste por laboratorio y las medidas ante ataques distribuidos.
3. **Configuración y entrada.** Se añadieron cabeceras HTTP, cookies seguras en Render, errores CSRF en JSON y un límite de 1 MiB por solicitud. Las consultas revisadas usan parámetros SQLAlchemy. Se preservaron los estilos en línea y las fuentes externas bajo CSP. Falta validar la CSP en navegador y probar la cadena de proxy en staging.
4. **Integridad académica.** Un intento debe validar tiempo, asignación, estado y propiedad en el servidor. Debe impedir que una respuesta enlace una pregunta ajena al examen o una opción ajena a la pregunta. Las señales del navegador requieren revisión antes de activar sanciones, especialmente para flujos de teclado, lectores de pantalla y dispositivos táctiles.
5. **Datos y recuperación.** Se comprobó la actualización Alembic y la correspondencia básica entre esquema y modelos. Queda revisar los borrados en cascada, los invariantes académicos entre tablas, los índices con volumen representativo y el acceso de mínimo privilegio para conexiones de aplicación y migración.
6. **Operación.** Los eventos de autenticación y de mutación administrativa usan identificadores internos. Falta la política de retención de logs, alertas y un ensayo de restauración. Los modelos y respaldos históricos merecen revisión antes de reutilizar código antiguo.

## OWASP Top 10

| Categoría 2025 | Evidencia y seguimiento |
| --- | --- |
| A01 Control de acceso | Permisos y propiedad comprobados en las rutas disponibles de grupos. Replicar en los futuros recursos académicos |
| A02 Configuración insegura | Cabeceras, cookies y configuración de staging preparadas. Verificar proxy, TLS y PostgreSQL en el entorno |
| A03 Cadena de suministro | `pip check` y `pip-audit` pasan sobre los paquetes declarados. CI incorpora los controles |
| A04 Criptografía | Argon2 y clave de sesión externa. Queda revisar rotación y TLS de conexión PostgreSQL |
| A05 Inyección | Consultas ORM parametrizadas y Jinja con escape. Las plantillas JS de demostración que usan HTML dinámico requieren revisión antes de incorporar datos reales |
| A06 Diseño inseguro | Falta un modelo de estados y plazos de intentos impuesto por el servidor |
| A07 Autenticación | Límite compartido, CSRF y sesiones con caducidad. Recuperación de cuentas y revocación central pendientes |
| A08 Integridad | Migraciones versionadas y CI preparada. La integridad de respuestas y calificaciones aún requiere reglas de dominio |
| A09 Registros y alertas | Eventos básicos registrados sin contraseñas ni correos. Falta configurar alertas, acceso y retención |
| A10 Condiciones excepcionales | Se corrigieron errores de validación en altas y hash inválido. Falta cobertura transversal de errores de infraestructura |

[OWASP Top 10 de 2025](https://top10.owasp.org/2025/)

El análisis local de secretos empleó patrones con salida limitada a rutas y Gitleaks con redacción completa. `.env` está ignorado y el análisis del historial Git no encontró coincidencias. `pip-audit` no detectó vulnerabilidades conocidas en las versiones fijadas durante esta revisión.
