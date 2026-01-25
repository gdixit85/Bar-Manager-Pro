"""
Authentication Routes Blueprint

Handles PIN-based login and logout functionality.
"""

from flask import Blueprint, request, session, jsonify
import logging

auth_bp = Blueprint('auth', __name__)
access_logger = logging.getLogger('access')


@auth_bp.route("/login", methods=["POST"])
def login():
    """Handle PIN-based authentication."""
    from services import get_or_create_setting
    from routes.dashboard import get_dashboard_data
    
    pin = request.form.get("pin")
    access_logger.info("Login attempt with PIN")
    
    setting = get_or_create_setting()
    if pin and pin == setting.login_pin:
        session.permanent = True
        session["logged_in"] = True
        dashboard_data = get_dashboard_data()
        access_logger.info("Login successful")
        return jsonify({"success": True, "dashboardData": dashboard_data})
    else:
        access_logger.info("Login failed: Invalid PIN")
        return jsonify({"error": "Invalid PIN"}), 401


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Handle user logout."""
    session.pop("logged_in", None)
    return jsonify({"success": True, "message": "Logged out successfully"})
