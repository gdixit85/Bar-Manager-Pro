"""
Dashboard Routes Blueprint

Handles dashboard data retrieval, configuration, and brands endpoints.
"""

from flask import Blueprint, jsonify, send_from_directory, current_app
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
import json
import logging

dashboard_bp = Blueprint('dashboard', __name__)
error_logger = logging.getLogger('error')


def get_dashboard_data():
    """Core dashboard data calculation logic."""
    from models import db, Sale, Stock, SKU, Brand
    from services import get_or_create_setting
    
    today = date.today()
    yesterday = today - timedelta(days=1)
    
    # Get settings for thresholds
    setting = get_or_create_setting()
    low_stock_threshold = setting.low_stock_threshold

    # Calculate previous day revenue
    yesterday_sales = Sale.query.filter_by(date=yesterday).all()
    previous_day_revenue = sum(sale.revenue for sale in yesterday_sales)
    
    # Calculate today's revenue
    today_sales = Sale.query.filter_by(date=today).all()
    today_revenue = sum(sale.revenue for sale in today_sales)

    # Calculate monthly revenue (current month)
    month_start = today.replace(day=1)
    monthly_sales = Sale.query.filter(
        Sale.date >= month_start, Sale.date <= today
    ).all()
    monthly_revenue = sum(sale.revenue for sale in monthly_sales)
    monthly_tax = sum(sale.vat_amount for sale in monthly_sales)

    # Get low stock alerts
    low_stock_items = []
    stocks = Stock.query.filter(
        Stock.quantity_in_stock < low_stock_threshold, Stock.quantity_in_stock > 0
    ).all()
    for stock in stocks:
        sku = db.session.get(SKU, stock.sku_id)
        if sku:
            low_stock_items.append(
                f"{sku.brand.name} {sku.size} ({stock.quantity_in_stock})"
            )

    # Get expiry alerts (items expiring within 30 days)
    expiry_alerts = []
    thirty_days_from_now = today + timedelta(days=30)
    stocks_with_expiry = Stock.query.filter(
        Stock.expiry_date.isnot(None),
        Stock.expiry_date <= thirty_days_from_now,
        Stock.expiry_date >= today,
    ).all()

    for stock in stocks_with_expiry:
        sku = db.session.get(SKU, stock.sku_id)
        if sku:
            days_left = (stock.expiry_date - today).days
            expiry_alerts.append(f"{sku.brand.name} {sku.size} ({days_left} days)")

    # Get revenue trend data for chart (last 12 months)
    revenue_trend = []
    for months_back in range(11, -1, -1):
        month_start_chart = today.replace(day=1) - relativedelta(months=months_back)
        month_end = (month_start_chart.replace(day=28) + timedelta(days=4)).replace(
            day=1
        ) - timedelta(days=1)

        monthly_revenue_chart = (
            db.session.query(db.func.sum(Sale.revenue))
            .filter(Sale.date >= month_start_chart, Sale.date <= month_end)
            .scalar()
            or 0
        )

        revenue_trend.append(
            {
                "month": month_start_chart.strftime("%b %Y"),
                "revenue": float(monthly_revenue_chart),
            }
        )

    return {
        "today_revenue": float(today_revenue),
        "previous_day_revenue": float(previous_day_revenue),
        "monthly_revenue": float(monthly_revenue),
        "monthly_tax": float(monthly_tax),
        "low_stock_alerts": low_stock_items,
        "expiry_alerts": expiry_alerts,
        "revenue_trend": revenue_trend,
        "brands": [{"id": brand.id, "name": brand.name} for brand in Brand.query.all()],
    }


@dashboard_bp.route("/")
def index():
    """Serve the React app."""
    return send_from_directory(current_app.static_folder, "index.html")


@dashboard_bp.route("/dashboard")
def dashboard():
    """Get dashboard data endpoint."""
    return jsonify(get_dashboard_data())


@dashboard_bp.route("/api/config")
def get_config():
    """Get application configuration."""
    from services import get_config_path
    config_path = get_config_path()
    try:
        with open(config_path, "r") as f:
            config_data = json.load(f)
        return jsonify(config_data)
    except FileNotFoundError:
        return jsonify({"barName": "Bar Manager", "dashboardTitle": "Dashboard"})
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid configuration file format."}), 500


@dashboard_bp.route("/brands", methods=["GET"])
def get_brands():
    """Get list of all brands."""
    from models import Brand
    try:
        brands = Brand.query.order_by(Brand.name).all()
        return jsonify([{"id": brand.id, "name": brand.name} for brand in brands])
    except Exception as e:
        error_logger.error(f"Error fetching brands: {str(e)}", exc_info=True)
        return jsonify({"error": "Could not retrieve brands"}), 500


@dashboard_bp.route("/favicon.ico")
def favicon():
    """Serve favicon."""
    return send_from_directory(current_app.static_folder, "favicon.ico")


@dashboard_bp.route("/jinja_static/<path:filename>")
def jinja_static(filename):
    """Route for legacy static files used by Jinja2 templates."""
    from services import resource_path
    legacy_static_folder = resource_path("static")
    return send_from_directory(legacy_static_folder, filename)
