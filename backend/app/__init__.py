from pathlib import Path

from flask import Flask, jsonify, render_template

from app.extensions import db, migrate, csrf
from config import Config


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Inicializar extensiones
    db.init_app(app)
    csrf.init_app(app)

    project_root = Path(__file__).resolve().parents[2]
    migrations_dir = project_root / "database" / "migrations"

    migrate.init_app(
        app,
        db,
        directory=str(migrations_dir)
    )

    from app import models
    from app.commands import register_commands
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp

    register_commands(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)

    @app.get("/login")
    def login_page():
        return render_template("auth/login.html")

    @app.get("/")
    def home():
        return jsonify({
            "project": "SecureExam",
            "status": "running"
        })

    @app.get("/health")
    def health():
        return jsonify({
            "status": "healthy",
            "service": "backend"
        }), 200

    return app
