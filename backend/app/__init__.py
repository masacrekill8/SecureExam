import logging
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from app.extensions import db, migrate, csrf
from config import Config
from app.routes.admin import admin_bp
from app.traffic import install_traffic_guard

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config is not None:
        app.config.update(test_config)
    app.logger.setLevel(logging.INFO)

    proxy_hops = app.config['TRUSTED_PROXY_HOPS']
    if proxy_hops:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxy_hops, x_proto=proxy_hops)

    # Inicializar extensiones
    db.init_app(app)
    install_traffic_guard(app)
    csrf.init_app(app)

    project_root = Path(__file__).resolve().parents[2]
    migrations_dir = project_root / "database" / "migrations"

    migrate.init_app(
        app,
        db,
        directory=str(migrations_dir)
    )

    from app.commands import register_commands
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.exams import exams_bp
    from app.routes.groups import groups_bp
    register_commands(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(exams_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(groups_bp)

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        return jsonify(error="Token de seguridad inválido o expirado.", code="csrf_invalid"), 400

    @app.after_request
    def security_headers(response):
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        if app.config['SESSION_COOKIE_SECURE'] and request.is_secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        if request.endpoint != 'static':
            response.headers['Cache-Control'] = 'no-store'
        return response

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
