# auth/__init__.py
from flask import Blueprint
from .routes import auth_bp
from .admin_routes import auth_admin_bp

def init_auth(app):
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(auth_admin_bp, url_prefix='/auth')
