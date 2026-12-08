# SecureExam

Plataforma web de evaluación académica con Flask, SQLAlchemy, PostgreSQL y Alembic. Los paneles consultan PostgreSQL a través de Flask. El profesor puede preparar y publicar exámenes para sus grupos. El estudiante puede responder con autoguardado y consultar las notas automáticas o publicadas por el docente. [Estado del proyecto](docs/PROGRESO.md)

## Instalación local

Usa Python 3.14 y PostgreSQL 17 o una instancia local compatible. Si todavía no tienes un entorno virtual ni un archivo `.env`, créalos a partir de este repositorio.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cp -n .env.example .env
```

Completa `SECRET_KEY` y `POSTGRES_PASSWORD` en `.env` con valores propios. Para una instalación nueva, inicia la base de datos de desarrollo con Compose y aplica las migraciones antes de crear cuentas.

```sh
docker compose up -d --wait db
.venv/bin/python -m flask --app backend/run.py db upgrade
.venv/bin/python -m flask --app backend/run.py seed-roles
.venv/bin/python -m flask --app backend/run.py seed-permissions
.venv/bin/python -m flask --app backend/run.py create-admin
.venv/bin/python backend/run.py
```

Abre `http://127.0.0.1:5000/login`. Utiliza una base PostgreSQL local aislada con nombre `secureexam_test*` para pytest. La suite aplica migraciones y añade registros de prueba. Define `SECUREEXAM_TEST_DATABASE_URL` antes de ejecutar la suite en local.

```sh
.venv/bin/python -m pip install pytest==9.2.0
.venv/bin/python -m pytest -q
```

## Documentación

- [Auditoría inicial](docs/AUDITORIA.md)
- [Arquitectura y API](docs/API.md)
- [Operación y recuperación](docs/OPERACION.md)
- Manuales de usuario en PDF para [administración](docs/manuales/manual-administrador.pdf), [profesorado](docs/manuales/manual-profesor.pdf) y [estudiantes](docs/manuales/manual-estudiante.pdf).
