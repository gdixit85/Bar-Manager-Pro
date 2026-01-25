"""
Route Blueprints Package

This package contains modular Flask blueprints for the Bar Manager Pro application.
"""

from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.sales import sales_bp
from routes.inventory import inventory_bp
from routes.reports import reports_bp
from routes.settings import settings_bp


def register_blueprints(app):
    """Register all blueprints with the Flask app."""
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(settings_bp)
