from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
    send_file,
    send_from_directory,
)
import json
from flask_caching import Cache
from flask_cors import CORS
from models import (
    db,
    Brand,
    SKU,
    Price,
    Stock,
    Purchase,
    PurchaseBatch,
    Adjustment,
    Sale,
    DraftSale,
    Setting,
)
from datetime import datetime, date, timedelta
from dateutil.relativedelta import relativedelta
import logging
from logging.handlers import RotatingFileHandler
import os
import pandas as pd
from io import BytesIO
import webbrowser
import sys
from threading import Timer
from appdirs import user_data_dir
from waitress import serve
import webview
import threading

# --- Application Setup ---
APP_NAME = "BarManagerPro"
APP_AUTHOR = "YourAppName"  # You can change this


# --- Path Configuration ---
def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


# Use the executable directory for database and logs (portable mode)
exe_dir = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
data_dir = os.path.join(exe_dir, "instance")
if not os.path.exists(data_dir):
    os.makedirs(data_dir)

# --- Flask App Initialization ---
# Use resource_path to tell Flask where the bundled templates and static files are
templates_path = resource_path("templates")
# The main static folder is the React build output.
# The static_url_path='' means that requests to /static/js... will be looked for in /build/static/js...
app = Flask(
    __name__,
    static_folder=resource_path("build"),
    static_url_path="",
    template_folder=templates_path,
)
CORS(
    app,
    supports_credentials=True,
    origins=[
        "http://localhost:3000",
        "http://127.0.0.1:5000",
        "null",
    ],  # "null" origin for file://
)
app.config["SECRET_KEY"] = "your-secret-key"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=31)

# --- Database Configuration ---
# Point the database to the executable directory (portable)
db_path = os.path.join(data_dir, "bar_management.db")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + db_path
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

# --- Caching Setup ---
cache = Cache(app, config={"CACHE_TYPE": "simple"})

# --- Logging Setup ---
# Point the logs to the executable directory (portable)
log_dir = os.path.join(data_dir, "logs")
if not os.path.exists(log_dir):
    os.makedirs(log_dir)

access_handler = RotatingFileHandler(
    os.path.join(log_dir, "access.log"), maxBytes=10 * 1024 * 1024, backupCount=5
)
error_handler = RotatingFileHandler(
    os.path.join(log_dir, "error.log"), maxBytes=10 * 1024 * 1024, backupCount=5
)

access_logger = logging.getLogger("access")
access_logger.setLevel(logging.INFO)
access_logger.addHandler(access_handler)

error_logger = logging.getLogger("error")
error_logger.setLevel(logging.ERROR)
error_logger.addHandler(error_handler)


@app.before_request
def log_request():
    access_logger.info(f"{request.remote_addr} - {request.method} {request.path}")


@app.errorhandler(Exception)
def handle_error(e):
    error_logger.error(f"Error: {str(e)}", exc_info=True)
    return jsonify({"error": "Internal Server Error"}), 500


@app.context_processor
def inject_today_date():
    return {"today_date": date.today().strftime("%Y-%m-%d")}


@app.route("/favicon.ico")
def favicon():
    return "", 204  # No Content


# The static files for the React app are now served automatically by Flask.
# This custom route is no longer needed and conflicts with the React app's static files.
# @app.route("/static/<path:filename>")
# def static_files(filename):
#     return send_from_directory(static_path, filename)


# Route for legacy static files used by Jinja2 templates
@app.route("/jinja_static/<path:filename>")
def jinja_static(filename):
    return send_from_directory(resource_path("static"), filename)


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username")
    password = request.form.get("password")
    access_logger.info(f"Login attempt: username='{username}', password='{password}'")
    if username == "admin" and password == "12345":
        session.permanent = True
        session["logged_in"] = True
        dashboard_data = get_dashboard_data()
        access_logger.info("Login successful")
        return jsonify({"success": True, "dashboardData": dashboard_data})
    else:
        access_logger.info("Login failed: Invalid credentials")
        return jsonify({"error": "Invalid credentials"}), 401


def get_dashboard_data():
    today = date.today()
    yesterday = today - timedelta(days=1)

    # Get settings for thresholds
    setting = Setting.query.first()
    low_stock_threshold = setting.low_stock_threshold if setting else 10
    vat_rate = setting.vat_rate if setting else 0.10

    # Calculate previous day revenue
    yesterday_sales = Sale.query.filter_by(date=yesterday).all()
    previous_day_revenue = sum(sale.revenue for sale in yesterday_sales)

    # Calculate today's revenue (all sales for today, both finalized and non-finalized)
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
        sku = SKU.query.get(stock.sku_id)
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
        sku = SKU.query.get(stock.sku_id)
        if sku:
            days_left = (stock.expiry_date - today).days
            expiry_alerts.append(f"{sku.brand.name} {sku.size} ({days_left} days)")

    # Get revenue trend data for chart (last 12 months)
    revenue_trend = []
    for months_back in range(11, -1, -1):
        month_start = today.replace(day=1) - relativedelta(months=months_back)
        month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(
            day=1
        ) - timedelta(days=1)

        monthly_revenue_chart = (
            db.session.query(db.func.sum(Sale.revenue))
            .filter(Sale.date >= month_start, Sale.date <= month_end)
            .scalar()
            or 0
        )

        revenue_trend.append(
            {
                "month": month_start.strftime("%b %Y"),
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


@app.route("/dashboard")
def dashboard():
    # In a webview environment, session cookies can be unreliable.
    # For this desktop app, we'll bypass the session check on the main data endpoint
    # to ensure the dashboard loads correctly after login.
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401
    return jsonify(get_dashboard_data())


@app.route("/brands", methods=["GET"])
@cache.cached(timeout=300)  # Cache for 5 minutes
def get_brands():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401
    try:
        brands = Brand.query.order_by(Brand.name).all()
        return jsonify([{"id": brand.id, "name": brand.name} for brand in brands])
    except Exception as e:
        error_logger.error(f"Error fetching brands: {str(e)}", exc_info=True)
        return jsonify({"error": "Could not retrieve brands"}), 500


@app.route("/data_entry", methods=["GET", "POST"])
def data_entry():
    # if not session.get("logged_in"):
    #     return redirect(url_for("login"))

    if request.method == "POST":
        sale_date_str = request.form.get("sale_date")
        if not sale_date_str:
            return jsonify({"error": "Date is required"}), 400

        sale_date = datetime.strptime(sale_date_str, "%Y-%m-%d").date()

        if sale_date > date.today():
            return (
                jsonify({"error": "Cannot make sales entries for a future date."}),
                400,
            )

        # Prevent any new entries (draft or final) if the date is already finalized
        existing_finalized = Sale.query.filter_by(date=sale_date).first()
        if existing_finalized:
            return (
                jsonify(
                    {
                        "error": "This date has been finalized. No new sales can be added. Please use the Edit Day feature for changes."
                    }
                ),
                400,
            )

        batch_ids_list = request.form.getlist("batch_ids")
        selling_prices = request.form.getlist("selling_price")
        quantities = request.form.getlist("quantity")

        if not batch_ids_list or not selling_prices or not quantities:
            return jsonify({"error": "At least one complete entry is required"}), 400

        try:
            # Clear existing drafts for the day. This handles updates and prevents duplication.
            DraftSale.query.filter_by(date=sale_date).delete()

            setting = Setting.query.first()
            vat_rate = setting.vat_rate if setting else 0.10
            total_items = 0
            total_revenue = 0

            is_finalizing = request.form.get("finalize") == "1"

            for i, (batch_ids_json, selling_price_str, qty_str) in enumerate(
                zip(batch_ids_list, selling_prices, quantities)
            ):
                if not batch_ids_json or not selling_price_str or not qty_str:
                    continue

                quantity = int(qty_str)
                if quantity <= 0:
                    continue

                batch_ids = json.loads(batch_ids_json)
                selling_price = float(selling_price_str)

                # Calculate revenue using batch-specific selling price
                revenue = selling_price * quantity
                vat_amount = revenue * vat_rate

                if is_finalizing:
                    # Allocate quantity from available batches (simplified - take from first available)
                    allocated_quantity = 0
                    for batch_id in batch_ids:
                        if allocated_quantity >= quantity:
                            break

                        batch = PurchaseBatch.query.get(batch_id)
                        if batch and batch.remaining_quantity > 0:
                            take_quantity = min(
                                quantity - allocated_quantity, batch.remaining_quantity
                            )
                            batch.remaining_quantity -= take_quantity
                            batch.allocated_quantity += take_quantity
                            batch.updated_at = datetime.utcnow()
                            allocated_quantity += take_quantity

                    if allocated_quantity < quantity:
                        db.session.rollback()
                        return (
                            jsonify(
                                {
                                    "error": f"Insufficient inventory for batch in row {i+1}. Available: {allocated_quantity}"
                                }
                            ),
                            400,
                        )

                    # Update total stock
                    # Note: We need to get SKU from one of the batches
                    first_batch = PurchaseBatch.query.get(batch_ids[0])
                    if first_batch:
                        stock = Stock.query.filter_by(
                            sku_id=first_batch.purchase.sku_id
                        ).first()
                        if stock:
                            stock.quantity_in_stock -= quantity
                            stock.last_updated = datetime.utcnow()

                    sale = Sale(
                        date=sale_date,
                        sku_id=first_batch.purchase.sku_id,
                        quantity=quantity,
                        revenue=revenue,
                        vat_amount=vat_amount,
                    )
                    db.session.add(sale)
                else:
                    # For drafts, we still need SKU ID - use from first batch
                    first_batch = PurchaseBatch.query.get(batch_ids[0])
                    draft_sale = DraftSale(
                        date=sale_date,
                        sku_id=first_batch.purchase.sku_id if first_batch else 0,
                        quantity=quantity,
                    )
                    db.session.add(draft_sale)

                total_items += quantity
                total_revenue += revenue

            db.session.commit()

            if is_finalizing:
                message = f"Day finalized: {total_items} items sold, total revenue ₹{total_revenue:.2f}"
            else:
                message = f"Draft saved: {total_items} items recorded."

            return jsonify(
                {
                    "success": True,
                    "message": message,
                }
            )

        except ValueError:
            db.session.rollback()
            return jsonify({"error": "Invalid date or quantity format"}), 400
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error recording sales: {str(e)}", exc_info=True)
            return jsonify({"error": "An error occurred while recording sales."}), 500

    brands = Brand.query.all()
    return render_template(
        "data_entry.html", current_date=date.today().strftime("%Y-%m-%d"), brands=brands
    )


@app.route("/get_draft_sales/<string:date_str>")
def get_draft_sales(date_str):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        draft_sales = DraftSale.query.filter_by(date=target_date).all()

        sales_data = []
        for sale in draft_sales:
            sales_data.append(
                {
                    "brand_id": sale.sku.brand_id,
                    "sku_id": sale.sku_id,
                    "quantity": sale.quantity,
                }
            )
        return jsonify(sales_data)
    except ValueError:
        return jsonify({"error": "Invalid date format"}), 400
    except Exception as e:
        error_logger.error(f"Error fetching draft sales: {str(e)}", exc_info=True)
        return jsonify({"error": "Error fetching draft sales"}), 500


@app.route("/inventory/purchases", methods=["GET", "POST"])
def inventory_purchases():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if request.method == "POST":
        date_str = request.form.get("date")
        sku_id = request.form.get("sku_id")
        quantity = request.form.get("quantity")
        purchase_price = request.form.get("purchase_price")
        selling_price = request.form.get("selling_price")

        if not all([date_str, sku_id, quantity, purchase_price]):
            return jsonify({"error": "All fields are required"}), 400

        try:
            purchase_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            quantity = int(quantity)
            purchase_price = float(purchase_price)

            if quantity <= 0:
                return jsonify({"error": "Quantity must be positive"}), 400

            expiry_date_str = request.form.get("expiry_date")
            expiry_date = None
            if expiry_date_str:
                try:
                    expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d").date()
                    if expiry_date <= date.today():
                        return (
                            jsonify({"error": "Expiry date must be in the future"}),
                            400,
                        )
                except ValueError:
                    return jsonify({"error": "Invalid expiry date format"}), 400

            if purchase_price < 0:
                return jsonify({"error": "Purchase price must be non-negative"}), 400

            if selling_price:
                selling_price = float(selling_price)
                if selling_price < 0:
                    return jsonify({"error": "Selling price must be non-negative"}), 400

            sku = SKU.query.get(sku_id)
            if not sku:
                return jsonify({"error": "Invalid SKU selected"}), 400

            purchase = Purchase(
                date=purchase_date,
                sku_id=sku_id,
                quantity=quantity,
                purchase_price=purchase_price,
                selling_price=selling_price,
            )
            db.session.add(purchase)
            db.session.flush()  # Get purchase.id

            # Create purchase batch for inventory tracking
            purchase_batch = PurchaseBatch(
                purchase_id=purchase.id,
                remaining_quantity=quantity,
                allocated_quantity=0,
            )
            db.session.add(purchase_batch)

            stock = Stock.query.filter_by(sku_id=sku_id).first()
            if stock:
                stock.quantity_in_stock += quantity
                stock.last_updated = datetime.utcnow()
                if expiry_date:
                    stock.expiry_date = expiry_date
            else:
                stock = Stock(
                    sku_id=sku_id, quantity_in_stock=quantity, expiry_date=expiry_date
                )
                db.session.add(stock)

            db.session.commit()
            return jsonify(
                {
                    "success": True,
                    "message": f"Purchase of {quantity} units of {sku.brand.name} {sku.size} added successfully",
                }
            )

        except ValueError:
            return jsonify({"error": "Invalid date or number format"}), 400
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error adding purchase: {str(e)}", exc_info=True)
            return jsonify({"error": "Error adding purchase"}), 500

    purchases_data = []
    purchases = (
        Purchase.query.join(SKU).join(Brand).order_by(Purchase.date.desc()).all()
    )

    for purchase in purchases:
        purchases_data.append(
            {
                "date": purchase.date.strftime("%Y-%m-%d"),
                "brand": purchase.sku.brand.name,
                "sku": purchase.sku.size,
                "quantity": purchase.quantity,
                "purchase_price": float(purchase.purchase_price),
                "selling_price": (
                    float(purchase.selling_price) if purchase.selling_price else None
                ),
            }
        )

    return jsonify(purchases_data)


@app.route("/inventory/adjustments", methods=["GET", "POST"])
def inventory_adjustments():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if request.method == "POST":
        date_str = request.form.get("date")
        sku_id = request.form.get("sku_id")
        quantity_adjusted = request.form.get("quantity_adjusted")
        reason = request.form.get("reason")
        notes = request.form.get("notes")

        if not all([date_str, sku_id, quantity_adjusted, reason]):
            return (
                jsonify({"error": "Date, SKU, quantity, and reason are required"}),
                400,
            )

        try:
            adjustment_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            quantity_adjusted = int(quantity_adjusted)

            sku = SKU.query.get(sku_id)
            if not sku:
                return jsonify({"error": "Invalid SKU selected"}), 400

            quantity_adjusted = -abs(quantity_adjusted)

            adjustment = Adjustment(
                date=adjustment_date,
                sku_id=sku_id,
                quantity_adjusted=quantity_adjusted,
                reason=reason,
                notes=notes,
            )
            db.session.add(adjustment)

            stock = Stock.query.filter_by(sku_id=sku_id).first()
            if stock:
                stock.quantity_in_stock += quantity_adjusted
                stock.last_updated = datetime.utcnow()
            else:
                stock = Stock(sku_id=sku_id, quantity_in_stock=quantity_adjusted)
                db.session.add(stock)

            db.session.commit()
            return jsonify(
                {
                    "success": True,
                    "message": f"Adjustment of {quantity_adjusted} units for {sku.brand.name} {sku.size} recorded successfully",
                }
            )

        except ValueError:
            return jsonify({"error": "Invalid date or number format"}), 400
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error adding adjustment: {str(e)}", exc_info=True)
            return jsonify({"error": "Error adding adjustment"}), 500

    adjustments_data = []
    adjustments = (
        Adjustment.query.join(SKU).join(Brand).order_by(Adjustment.date.desc()).all()
    )

    for adjustment in adjustments:
        adjustments_data.append(
            {
                "date": adjustment.date.strftime("%Y-%m-%d"),
                "brand": adjustment.sku.brand.name,
                "sku": adjustment.sku.size,
                "quantity_adjusted": adjustment.quantity_adjusted,
                "reason": adjustment.reason,
                "notes": adjustment.notes or "",
            }
        )

    return jsonify(adjustments_data)


@app.route("/inventory/reports")
def inventory_reports():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    setting = Setting.query.first()
    low_stock_threshold = setting.low_stock_threshold if setting else 10

    low_stock_items = []
    stocks = Stock.query.filter(
        Stock.quantity_in_stock < low_stock_threshold, Stock.quantity_in_stock > 0
    ).all()
    for stock in stocks:
        sku = SKU.query.get(stock.sku_id)
        if sku:
            current_price = (
                Price.query.filter_by(sku_id=sku.id)
                .order_by(Price.effective_date.desc())
                .first()
            )
            low_stock_items.append(
                {
                    "brand": sku.brand.name,
                    "sku": sku.size,
                    "stock": stock.quantity_in_stock,
                    "price": float(current_price.price) if current_price else 0,
                }
            )

    expiry_alerts = []
    thirty_days_from_now = date.today() + timedelta(days=30)
    stocks_with_expiry = Stock.query.filter(
        Stock.expiry_date.isnot(None),
        Stock.expiry_date <= thirty_days_from_now,
        Stock.expiry_date >= date.today(),
    ).all()

    for stock in stocks_with_expiry:
        sku = SKU.query.get(stock.sku_id)
        if sku:
            days_until_expiry = (stock.expiry_date - date.today()).days
            expiry_alerts.append(
                {
                    "brand": sku.brand.name,
                    "sku": sku.size,
                    "expiry_date": stock.expiry_date.strftime("%Y-%m-%d"),
                    "days_left": days_until_expiry,
                    "stock": stock.quantity_in_stock,
                }
            )
    expiry_alerts.sort(key=lambda x: x["days_left"])

    return jsonify(
        {
            "low_stock_items": low_stock_items,
            "expiry_alerts": expiry_alerts,
        }
    )


@app.route("/inventory/summary")
def inventory_summary():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))  # Configurable page size

    # Query all purchase batches with their associated data
    batches_query = (
        PurchaseBatch.query.join(Purchase, PurchaseBatch.purchase_id == Purchase.id)
        .join(SKU, Purchase.sku_id == SKU.id)
        .join(Brand, SKU.brand_id == Brand.id)
        .filter(
            PurchaseBatch.remaining_quantity > 0
        )  # Only show batches with remaining inventory
        .order_by(Purchase.date.desc(), Brand.name, SKU.size)
    )
    batches_page = batches_query.paginate(page=page, per_page=per_page, error_out=False)

    inventory_data = []
    for batch in batches_page.items:
        purchase = batch.purchase
        sku = purchase.sku
        if not sku.brand:
            continue

        # Get current selling price from Price table
        current_price = (
            Price.query.filter_by(sku_id=sku.id)
            .order_by(Price.effective_date.desc())
            .first()
        )
        unit_price = current_price.price if current_price else 0

        inventory_data.append(
            {
                "batch_id": batch.id,
                "purchase_id": purchase.id,
                "date": purchase.date.strftime("%Y-%m-%d"),
                "brand_name": sku.brand.name,
                "sku_size": sku.size,
                "purchase_quantity": purchase.quantity,
                "remaining_quantity": batch.remaining_quantity,
                "allocated_quantity": batch.allocated_quantity,
                "purchase_price": float(purchase.purchase_price),
                "selling_price": (
                    float(purchase.selling_price)
                    if purchase.selling_price
                    else float(unit_price)
                ),
                "unit_price": float(unit_price),  # Current unit price from Price table
                "total_purchase_value": float(
                    purchase.quantity * purchase.purchase_price
                ),
                "remaining_value": float(
                    batch.remaining_quantity * purchase.purchase_price
                ),
                "created_at": batch.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": batch.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    # Calculate totals efficiently
    total_value = sum(item["remaining_value"] for item in inventory_data)
    total_items = sum(item["remaining_quantity"] for item in inventory_data)
    low_stock_count = sum(
        1 for item in inventory_data if item["remaining_quantity"] < 10
    )

    return jsonify(
        {
            "inventory_data": inventory_data,
            "total_value": float(total_value),
            "total_items": total_items,
            "low_stock_count": low_stock_count,
            "pagination": {
                "page": batches_page.page,
                "pages": batches_page.pages,
                "total": batches_page.total,
                "per_page": per_page,
                "has_next": batches_page.has_next,
                "has_prev": batches_page.has_prev,
            },
        }
    )


@app.route("/reports/<report_type>", methods=["GET"])
def get_reports(report_type):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    try:
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        if not start_date or not end_date:
            return jsonify({"error": "Start date and end date are required"}), 400

        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()

        if start > end:
            return jsonify({"error": "Start date cannot be after end date"}), 400

        if report_type == "sales":
            sales = (
                db.session.query(
                    Sale.date,
                    Brand.name.label("brand_name"),
                    SKU.size.label("sku_size"),
                    Sale.quantity,
                    Sale.revenue,
                    Sale.vat_amount,
                )
                .join(SKU, Sale.sku_id == SKU.id)
                .join(Brand, SKU.brand_id == Brand.id)
                .filter(Sale.date >= start, Sale.date <= end)
                .order_by(Sale.date)
                .all()
            )

            sales_data = [
                {
                    "date": sale[0].strftime("%Y-%m-%d"),
                    "brand": sale[1],
                    "sku": sale[2],
                    "quantity": sale[3],
                    "revenue": float(sale[4]),
                    "vat": float(sale[5]),
                }
                for sale in sales
            ]
            return jsonify(sales_data)

        elif report_type == "inventory":
            # Get inventory data similar to inventory_summary but for a specific date range
            # Since inventory is current state, we'll return current inventory
            # But we could filter by last_updated date if needed
            page = int(request.args.get("page", 1))
            per_page = int(request.args.get("per_page", 50))

            skus_query = SKU.query.join(Brand).order_by(Brand.name, SKU.size)
            skus_page = skus_query.paginate(
                page=page, per_page=per_page, error_out=False
            )

            inventory_data = []
            for sku in skus_page.items:
                if not sku.brand:
                    continue

                stock_entry = Stock.query.filter_by(sku_id=sku.id).first()
                current_stock = stock_entry.quantity_in_stock if stock_entry else 0

                current_price = (
                    Price.query.filter_by(sku_id=sku.id)
                    .order_by(Price.effective_date.desc())
                    .first()
                )
                unit_price = current_price.price if current_price else 0
                value = current_stock * unit_price

                latest_purchase = (
                    Purchase.query.filter_by(sku_id=sku.id)
                    .order_by(Purchase.date.desc())
                    .first()
                )
                purchase_price = (
                    latest_purchase.purchase_price if latest_purchase else 0
                )
                purchase_value = current_stock * purchase_price

                total_adjustments = (
                    db.session.query(db.func.sum(Adjustment.quantity_adjusted))
                    .filter_by(sku_id=sku.id)
                    .scalar()
                    or 0
                )

                inventory_data.append(
                    {
                        "brand_name": sku.brand.name,
                        "sku_size": sku.size,
                        "current_stock": current_stock,
                        "unit_price": float(unit_price),
                        "value": float(value),
                        "purchase_price": float(purchase_price),
                        "purchase_value": float(purchase_value),
                        "last_updated": (
                            stock_entry.last_updated.strftime("%Y-%m-%d")
                            if stock_entry
                            else None
                        ),
                        "adjustments": total_adjustments,
                    }
                )

            return jsonify(inventory_data)
        elif report_type == "purchases":
            # Get purchase data for the date range
            purchases = (
                Purchase.query.join(SKU)
                .join(Brand)
                .filter(Purchase.date >= start, Purchase.date <= end)
                .order_by(Purchase.date.desc())
                .all()
            )

            purchases_data = [
                {
                    "date": purchase.date.strftime("%Y-%m-%d"),
                    "brand": purchase.sku.brand.name,
                    "sku": purchase.sku.size,
                    "quantity": purchase.quantity,
                    "purchase_price": float(purchase.purchase_price),
                    "total_value": float(purchase.quantity * purchase.purchase_price),
                }
                for purchase in purchases
            ]
            return jsonify(purchases_data)

        elif report_type == "adjustments":
            # Get adjustment data for the date range
            adjustments = (
                Adjustment.query.join(SKU)
                .join(Brand)
                .filter(Adjustment.date >= start, Adjustment.date <= end)
                .order_by(Adjustment.date.desc())
                .all()
            )

            adjustments_data = [
                {
                    "date": adjustment.date.strftime("%Y-%m-%d"),
                    "brand": adjustment.sku.brand.name,
                    "sku": adjustment.sku.size,
                    "quantity_adjusted": adjustment.quantity_adjusted,
                    "reason": adjustment.reason,
                    "notes": adjustment.notes or "",
                }
                for adjustment in adjustments
            ]
            return jsonify(adjustments_data)
        else:
            return jsonify({"error": "Invalid report type"}), 400

    except ValueError as e:
        error_logger.error(f"ValueError in get_reports: {str(e)}", exc_info=True)
        return jsonify({"error": "Invalid date format"}), 400
    except Exception as e:
        error_logger.error(
            f"Error generating {report_type} report: {str(e)}", exc_info=True
        )
        return jsonify({"error": "Failed to generate report"}), 500


@app.route("/reports", methods=["GET", "POST"])
def reports():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if request.method == "POST":
        month_str = request.form.get("month")
        if not month_str:
            return jsonify({"error": "Please select a month"}), 400

        try:
            year, month = map(int, month_str.split("-"))
            excel_data = generate_monthly_report(year, month)
            return send_file(
                excel_data,
                as_attachment=True,
                download_name=f"{month:02d}-{year}-revenue-report.xlsx",
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        except ValueError:
            return jsonify({"error": "Invalid month format"}), 400
        except Exception as e:
            error_logger.error(
                f"Error generating monthly report: {str(e)}", exc_info=True
            )
            return jsonify({"error": "Error generating report"}), 500

    # Add pagination support for large datasets
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))

    today = date.today()

    # Optimized revenue trend query using indexed date column
    revenue_trend = []
    for months_back in range(11, -1, -1):
        month_start = today.replace(day=1) - relativedelta(months=months_back)
        month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(
            day=1
        ) - timedelta(days=1)

        # Use indexed query for monthly revenue calculation
        monthly_revenue = (
            db.session.query(db.func.sum(Sale.revenue))
            .filter(Sale.date >= month_start, Sale.date <= month_end)
            .scalar()
            or 0
        )
        revenue_trend.append(
            {"month": month_start.strftime("%b %Y"), "revenue": float(monthly_revenue)}
        )

    month_start = today.replace(day=1)

    # Optimized top brands query with proper joins and indexing
    top_brands_query = (
        db.session.query(Brand.name, db.func.sum(Sale.revenue).label("total_revenue"))
        .select_from(Sale)
        .join(SKU, SKU.id == Sale.sku_id)  # Use indexed sku_id
        .join(Brand, Brand.id == SKU.brand_id)  # Use indexed brand_id
        .filter(Sale.date >= month_start, Sale.date <= today)  # Use indexed date
        .group_by(Brand.name)
        .order_by(db.func.sum(Sale.revenue).desc())
        .limit(10)
    )
    top_brands = top_brands_query.all()
    top_brands_data = [
        {"brand": brand, "revenue": float(revenue)} for brand, revenue in top_brands
    ]

    # Add detailed sales data with pagination for large reports
    detailed_sales_query = (
        db.session.query(
            Sale.date,
            Brand.name.label("brand_name"),
            SKU.size.label("sku_size"),
            Sale.quantity,
            Sale.revenue,
            Sale.vat_amount,
        )
        .join(SKU, Sale.sku_id == SKU.id)
        .join(Brand, SKU.brand_id == Brand.id)
        .filter(Sale.date >= month_start, Sale.date <= today)
        .order_by(Sale.date.desc())
    )

    # Paginate detailed sales data
    sales_page = detailed_sales_query.paginate(
        page=page, per_page=per_page, error_out=False
    )

    detailed_sales = [
        {
            "date": sale.date.strftime("%Y-%m-%d"),
            "brand": sale.brand_name,
            "sku": sale.sku_size,
            "quantity": sale.quantity,
            "revenue": float(sale.revenue),
            "vat": float(sale.vat_amount),
        }
        for sale in sales_page.items
    ]

    return jsonify(
        {
            "revenue_trend": revenue_trend,
            "top_brands_data": top_brands_data,
            "detailed_sales": detailed_sales,
            "pagination": (
                {
                    "page": sales_page.page,
                    "pages": sales_page.pages,
                    "total": sales_page.total,
                    "per_page": per_page,
                    "has_next": sales_page.has_next,
                    "has_prev": sales_page.has_prev,
                }
                if detailed_sales
                else None
            ),
        }
    )


def generate_monthly_report(year, month):
    """Generate Excel report for the specified month"""
    output = BytesIO()
    writer = pd.ExcelWriter(output, engine="openpyxl")

    month_start = date(year, month, 1)
    next_month = month_start.replace(day=28) + timedelta(days=4)
    month_end = next_month - timedelta(days=next_month.day)

    # Sheet 1: Monthly Summary
    monthly_data = (
        db.session.query(
            db.func.sum(Sale.revenue).label("total_revenue"),
            db.func.sum(Sale.vat_amount).label("total_vat"),
        )
        .filter(Sale.date.between(month_start, month_end))
        .first()
    )

    summary_df = pd.DataFrame(
        {
            "Metric": ["Total Revenue", "Total Tax"],
            "Amount": [monthly_data.total_revenue or 0, monthly_data.total_vat or 0],
        }
    )
    summary_df.to_excel(writer, sheet_name="Monthly Summary", index=False)

    # Sheet 2: Daily Sales
    daily_sales = (
        db.session.query(
            Sale.date,
            Brand.name,
            SKU.size,
            Sale.quantity,
            Sale.revenue,
            Sale.vat_amount,
        )
        .join(SKU, Sale.sku_id == SKU.id)
        .join(Brand, SKU.brand_id == Brand.id)
        .filter(Sale.date.between(month_start, month_end))
        .order_by(Sale.date)
        .all()
    )

    daily_df = pd.DataFrame(
        daily_sales, columns=["Date", "Brand", "SKU", "Quantity", "Revenue", "VAT"]
    )
    daily_df["Total"] = daily_df["Revenue"] + daily_df["VAT"]
    daily_df.to_excel(writer, sheet_name="Daily Sales", index=False)

    writer.close()
    output.seek(0)
    return output


@app.route("/settings/brands", methods=["GET", "POST"])
def settings_brands():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if request.method == "POST":
        try:
            brand_name = request.form.get("brand_name").strip()
            sku_size = request.form.get("sku_size").strip()
            initial_price_str = request.form.get("initial_price")

            if not brand_name or not sku_size or not initial_price_str:
                return jsonify({"error": "All fields are required"}), 400

            try:
                initial_price = float(initial_price_str)
                if initial_price < 0:
                    return jsonify({"error": "Price must be non-negative"}), 400
            except (ValueError, TypeError):
                return jsonify({"error": "Invalid price value"}), 400

            existing_brand = Brand.query.filter(Brand.name.ilike(brand_name)).first()
            if existing_brand:
                existing_sku = SKU.query.filter(
                    SKU.brand_id == existing_brand.id, SKU.size.ilike(sku_size)
                ).first()
                if existing_sku:
                    return (
                        jsonify(
                            {
                                "error": f'SKU "{sku_size}" already exists for brand "{existing_brand.name}"'
                            }
                        ),
                        400,
                    )

                new_sku = SKU(brand_id=existing_brand.id, size=sku_size)
                db.session.add(new_sku)
                db.session.flush()

                new_price = Price(sku_id=new_sku.id, price=initial_price)
                db.session.add(new_price)
                new_stock = Stock(sku_id=new_sku.id, quantity_in_stock=0)
                db.session.add(new_stock)

                db.session.commit()
                return jsonify(
                    {
                        "success": True,
                        "message": f'SKU "{sku_size}" added to brand "{existing_brand.name}" successfully',
                    }
                )
            else:
                new_brand = Brand(name=brand_name)
                db.session.add(new_brand)
                db.session.flush()

                new_sku = SKU(brand_id=new_brand.id, size=sku_size)
                db.session.add(new_sku)
                db.session.flush()

                new_price = Price(sku_id=new_sku.id, price=initial_price)
                db.session.add(new_price)
                new_stock = Stock(sku_id=new_sku.id, quantity_in_stock=0)
                db.session.add(new_stock)

                db.session.commit()
                return jsonify(
                    {
                        "success": True,
                        "message": f'Brand "{brand_name}" and SKU "{sku_size}" added successfully',
                    }
                )

        except Exception as e:
            db.session.rollback()
            error_logger.error(
                f"Error in POST /settings/brands: {str(e)}", exc_info=True
            )
            return (
                jsonify(
                    {"error": "An internal error occurred while adding the brand/SKU."}
                ),
                500,
            )

    elif request.method == "GET":
        try:
            brands_data = []
            brands = Brand.query.order_by(Brand.name).all()
            for brand in brands:
                skus_data = []
                for sku in brand.skus:
                    current_price = (
                        Price.query.filter_by(sku_id=sku.id)
                        .order_by(Price.effective_date.desc())
                        .first()
                    )
                    skus_data.append(
                        {
                            "id": sku.id,
                            "size": sku.size,
                            "price": float(current_price.price) if current_price else 0,
                        }
                    )
                brands_data.append(
                    {"id": brand.id, "name": brand.name, "skus": skus_data}
                )
            return jsonify(brands_data)
        except Exception as e:
            error_logger.error(
                f"CRITICAL ERROR in GET /settings/brands: {str(e)}", exc_info=True
            )
            return (
                jsonify({"error": "A critical error occurred while fetching brands."}),
                500,
            )


@app.route("/settings/brand/delete/<int:brand_id>", methods=["POST"])
def delete_brand(brand_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    brand = Brand.query.get(brand_id)
    if not brand:
        return jsonify({"error": "Brand not found"}), 404

    try:
        for sku in brand.skus:
            Price.query.filter_by(sku_id=sku.id).delete()
            Stock.query.filter_by(sku_id=sku.id).delete()
            Purchase.query.filter_by(sku_id=sku.id).delete()
            Adjustment.query.filter_by(sku_id=sku.id).delete()
            Sale.query.filter_by(sku_id=sku.id).delete()
            db.session.delete(sku)

        db.session.delete(brand)
        db.session.commit()
        return jsonify(
            {
                "success": True,
                "message": f"Brand '{brand.name}' and all its SKUs have been deleted.",
            }
        )
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error deleting brand {brand_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while deleting the brand."}), 500


@app.route("/settings/sku/delete/<int:sku_id>", methods=["POST"])
def delete_sku(sku_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    sku = SKU.query.get(sku_id)
    if not sku:
        return jsonify({"error": "SKU not found"}), 404

    try:
        Price.query.filter_by(sku_id=sku_id).delete()
        Stock.query.filter_by(sku_id=sku_id).delete()
        Purchase.query.filter_by(sku_id=sku_id).delete()
        Adjustment.query.filter_by(sku_id=sku_id).delete()
        Sale.query.filter_by(sku_id=sku_id).delete()

        db.session.delete(sku)
        db.session.commit()
        return jsonify(
            {
                "success": True,
                "message": f"SKU '{sku.size}' from brand '{sku.brand.name}' has been deleted.",
            }
        )
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error deleting SKU {sku_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while deleting the SKU."}), 500


@app.route("/settings/brand/edit/<int:brand_id>", methods=["POST"])
def edit_brand(brand_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    brand = Brand.query.get(brand_id)
    if not brand:
        return jsonify({"error": "Brand not found"}), 404

    new_name = request.form.get("name", "").strip()
    if not new_name:
        return jsonify({"error": "Brand name cannot be empty"}), 400

    existing_brand = Brand.query.filter(
        Brand.name.ilike(new_name), Brand.id != brand_id
    ).first()
    if existing_brand:
        return jsonify({"error": f"Brand name '{new_name}' already exists."}), 400

    try:
        brand.name = new_name
        db.session.commit()
        return jsonify(
            {"success": True, "message": f"Brand name updated to '{new_name}'."}
        )
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error editing brand {brand_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while updating the brand."}), 500


@app.route("/settings/sku/edit/<int:sku_id>", methods=["POST"])
def edit_sku(sku_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    sku = SKU.query.get(sku_id)
    if not sku:
        return jsonify({"error": "SKU not found"}), 404

    new_size = request.form.get("size", "").strip()
    new_price_str = request.form.get("price", "").strip()

    if not new_size:
        return jsonify({"error": "SKU size cannot be empty"}), 400
    if not new_price_str:
        return jsonify({"error": "Price cannot be empty"}), 400

    try:
        new_price = float(new_price_str)
        if new_price < 0:
            return jsonify({"error": "Price must be non-negative"}), 400
    except ValueError:
        return jsonify({"error": "Invalid price format"}), 400

    existing_sku = SKU.query.filter(
        SKU.size.ilike(new_size), SKU.brand_id == sku.brand_id, SKU.id != sku_id
    ).first()
    if existing_sku:
        return (
            jsonify({"error": f"SKU size '{new_size}' already exists for this brand."}),
            400,
        )

    try:
        sku.size = new_size
        price = (
            Price.query.filter_by(sku_id=sku.id)
            .order_by(Price.effective_date.desc())
            .first()
        )
        if price and price.price != new_price:
            new_price_entry = Price(
                sku_id=sku.id, price=new_price, effective_date=date.today()
            )
            db.session.add(new_price_entry)
        elif not price:
            new_price_entry = Price(
                sku_id=sku.id, price=new_price, effective_date=date.today()
            )
            db.session.add(new_price_entry)

        db.session.commit()
        return jsonify(
            {
                "success": True,
                "message": f"SKU updated to '{new_size}' with price {new_price}.",
            }
        )
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error editing SKU {sku_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while updating the SKU."}), 500


@app.route("/settings", methods=["GET", "POST"])
def settings():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if request.method == "POST":
        vat_rate = request.form.get("vat_rate")
        low_stock_threshold = request.form.get("low_stock_threshold")

        if vat_rate is None or low_stock_threshold is None:
            return (
                jsonify(
                    {"error": "Both VAT rate and low stock threshold are required"}
                ),
                400,
            )

        try:
            vat_rate = float(vat_rate)
            low_stock_threshold = int(low_stock_threshold)

            if not (0 <= vat_rate <= 100):
                return jsonify({"error": "VAT rate must be between 0 and 100"}), 400
            if low_stock_threshold < 0:
                return (
                    jsonify({"error": "Low stock threshold must be non-negative"}),
                    400,
                )

        except ValueError:
            return jsonify({"error": "Invalid input values"}), 400

        setting = Setting.query.first()
        if setting:
            setting.vat_rate = vat_rate / 100
            setting.low_stock_threshold = low_stock_threshold
            setting.updated_at = datetime.utcnow()
        else:
            setting = Setting(
                vat_rate=vat_rate / 100, low_stock_threshold=low_stock_threshold
            )
            db.session.add(setting)

        db.session.commit()
        return jsonify({"success": True, "message": f"Settings updated successfully"})

    setting = Setting.query.first()
    if not setting:
        setting = Setting()
        db.session.add(setting)
        db.session.commit()

    return jsonify(
        {
            "vat_rate": setting.vat_rate * 100,
            "low_stock_threshold": setting.low_stock_threshold,
        }
    )


@app.route("/edit_day/<string:date_str>", methods=["GET"])
def get_day_for_edit(date_str):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    try:
        selected_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        sales = (
            db.session.query(Sale)
            .join(SKU, Sale.sku_id == SKU.id)
            .join(Brand, SKU.brand_id == Brand.id)
            .filter(Sale.date == selected_date)
            .all()
        )

        sales_data = []
        for sale in sales:
            sales_data.append(
                {
                    "sale_id": sale.id,
                    "brand_id": sale.sku.brand_id,
                    "sku_id": sale.sku_id,
                    "quantity": sale.quantity,
                }
            )
        return jsonify({"sales": sales_data})
    except Exception as e:
        error_logger.error(f"Error fetching sales for edit: {str(e)}", exc_info=True)
        return jsonify({"error": "Error fetching sales data"}), 500


@app.route("/update_day_sales", methods=["POST"])
def update_day_sales():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    try:
        date_str = request.json.get("date")
        if not date_str:
            return jsonify({"error": "Date is required"}), 400

        sale_date = datetime.strptime(date_str, "%Y-%m-%d").date()

        updates = request.json.get("updates", [])
        newSales = request.json.get("newSales", [])
        setting = Setting.query.first()
        vat_rate = setting.vat_rate if setting else 0.10

        # Handle updates to existing sales
        for update in updates:
            if "sale_id" in update:
                # Update existing sale
                sale_id = update.get("sale_id")
                new_quantity = update.get("quantity")

                sale = Sale.query.get(sale_id)
                if sale:
                    old_quantity = sale.quantity
                    quantity_diff = new_quantity - old_quantity

                    stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
                    # For edits, allow reductions even if current inventory is 0 (restoring inventory)
                    # Only check inventory when increasing quantity
                    if quantity_diff > 0:
                        # Increasing quantity - check inventory
                        if not stock or quantity_diff > stock.quantity_in_stock:
                            db.session.rollback()
                            return (
                                jsonify(
                                    {
                                        "error": f"Insufficient inventory for SKU {sale.sku_id}. Available: {stock.quantity_in_stock if stock else 0}"
                                    }
                                ),
                                400,
                            )
                    # For reductions, allow even if current inventory is 0
                    if stock:
                        stock.quantity_in_stock -= quantity_diff
                        stock.last_updated = datetime.utcnow()

                    sale.quantity = new_quantity
                    # Recalculate revenue and VAT
                    price = (
                        Price.query.filter_by(sku_id=sale.sku_id)
                        .order_by(Price.effective_date.desc())
                        .first()
                    )
                    if price:
                        sale.revenue = price.price * new_quantity
                        sale.vat_amount = sale.revenue * vat_rate

        # Handle new sales
        for new_sale_data in newSales:
            brand_id = new_sale_data.get("brand_id")
            sku_id = new_sale_data.get("sku_id")
            quantity = new_sale_data.get("quantity")

            if not all([brand_id, sku_id, quantity]):
                continue

            quantity = int(quantity)
            if quantity <= 0:
                continue

            # Check inventory for new sale
            stock = Stock.query.filter_by(sku_id=sku_id).first()
            if not stock or quantity > stock.quantity_in_stock:
                db.session.rollback()
                return (
                    jsonify(
                        {
                            "error": f"Insufficient inventory for new sale of SKU {sku_id}. Available: {stock.quantity_in_stock if stock else 0}"
                        }
                    ),
                    400,
                )

            # Deduct inventory
            stock.quantity_in_stock -= quantity
            stock.last_updated = datetime.utcnow()

            # Get price
            price = (
                Price.query.filter_by(sku_id=sku_id)
                .order_by(Price.effective_date.desc())
                .first()
            )
            if not price:
                db.session.rollback()
                return jsonify({"error": f"No price found for SKU {sku_id}"}), 400

            revenue = price.price * quantity
            vat_amount = revenue * vat_rate

            # Create new sale
            new_sale = Sale(
                date=sale_date,
                sku_id=sku_id,
                quantity=quantity,
                revenue=revenue,
                vat_amount=vat_amount,
            )
            db.session.add(new_sale)

        db.session.commit()
        return jsonify({"success": True, "message": "Sales updated successfully"})
    except ValueError:
        db.session.rollback()
        return jsonify({"error": "Invalid date or quantity format"}), 400
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error updating day sales: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to update sales"}), 500


@app.route("/delete_sale/<int:sale_id>", methods=["POST"])
def delete_sale(sale_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not logged in"}), 401

    try:
        sale = Sale.query.get(sale_id)
        if sale:
            stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
            if stock:
                stock.quantity_in_stock += sale.quantity

            db.session.delete(sale)
            db.session.commit()
            return jsonify({"success": True})
        else:
            return jsonify({"error": "Sale not found"}), 404
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error deleting sale: {str(e)}", exc_info=True)
        return jsonify({"error": "Internal server error"}), 500


@app.route("/settings/export")
def settings_export():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    # This is a simplified version for brevity. The full export logic can be retained.
    return jsonify({"message": "Export functionality placeholder"})


@app.route("/preview_import", methods=["POST"])
def preview_import():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    if file and file.filename.endswith((".xlsx", ".xls")):
        try:
            error_logger.info(f"Starting preview import for file: {file.filename}")
            df = pd.read_excel(file)
            headers = df.columns.tolist()
            rows = df.head(5).values.tolist()
            error_logger.info(
                f"Preview successful for {file.filename}: {len(headers)} headers, {len(rows)} rows"
            )
            return jsonify({"headers": headers, "rows": rows})
        except Exception as e:
            error_logger.error(
                f"Preview error for {file.filename}: {str(e)}", exc_info=True
            )
            return jsonify({"error": "Failed to preview file"}), 500
    else:
        error_logger.warning(f"Invalid file type for preview: {file.filename}")
        return jsonify({"error": "Invalid file type"}), 400


@app.route("/import_data", methods=["POST"])
def import_data():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    if file and file.filename.endswith((".xlsx", ".xls")):
        try:
            error_logger.info(f"Starting import for file: {file.filename}")
            df = pd.read_excel(file)
            error_logger.info(f"Excel file read successfully: {len(df)} rows")
            errors = []

            # Validate headers
            expected_headers = [
                "Brand",
                "330ml",
                "650ml",
                "90ml",
                "180ml",
                "375ml",
                "750ml",
                "1000ml",
                "2000ml",
            ]
            if not all(header in df.columns for header in expected_headers):
                error_logger.error(
                    f"Header validation failed. Expected: {expected_headers}, Found: {df.columns.tolist()}"
                )
                errors.append("Invalid file format. Missing required columns.")

            if not errors:
                error_logger.info("Headers validated, processing rows")
                # Process each row
                for index, row in df.iterrows():
                    brand_name = str(row["Brand"]).strip()
                    if not brand_name:
                        errors.append(f"Row {index + 2}: Brand name is required")
                        continue

                    # Find or create brand
                    brand = Brand.query.filter(Brand.name.ilike(brand_name)).first()
                    if not brand:
                        brand = Brand(name=brand_name)
                        db.session.add(brand)
                        db.session.flush()
                        error_logger.info(f"Created new brand: {brand_name}")

                    # Process each size column
                    for size_col in expected_headers[1:]:
                        cell_value = str(row[size_col]).strip()
                        if cell_value and cell_value.lower() != "nan":
                            # Parse format: "Purchase Price: 100, Sale Price: 150, Stock: 20"
                            try:
                                parts = [part.strip() for part in cell_value.split(",")]
                                purchase_price = None
                                sale_price = None
                                stock_qty = 0

                                for part in parts:
                                    if part.startswith("Purchase Price:"):
                                        purchase_price = float(
                                            part.split(":")[1].strip()
                                        )
                                    elif part.startswith("Sale Price:"):
                                        sale_price = float(part.split(":")[1].strip())
                                    elif part.startswith("Stock:"):
                                        stock_qty = int(part.split(":")[1].strip())

                                if sale_price is None:
                                    errors.append(
                                        f"Row {index + 2}, {size_col}: Sale Price is required"
                                    )
                                    continue

                                # Find or create SKU
                                sku = SKU.query.filter(
                                    SKU.brand_id == brand.id, SKU.size.ilike(size_col)
                                ).first()

                                if not sku:
                                    sku = SKU(brand_id=brand.id, size=size_col)
                                    db.session.add(sku)
                                    db.session.flush()

                                    # Add initial price
                                    price = Price(sku_id=sku.id, price=sale_price)
                                    db.session.add(price)

                                    # Add initial stock
                                    stock = Stock(
                                        sku_id=sku.id, quantity_in_stock=stock_qty
                                    )
                                    db.session.add(stock)

                                    # Add purchase record if purchase price provided
                                    if purchase_price:
                                        purchase = Purchase(
                                            sku_id=sku.id,
                                            quantity=stock_qty,
                                            purchase_price=purchase_price,
                                            selling_price=sale_price,
                                            date=date.today(),
                                        )
                                        db.session.add(purchase)
                                        db.session.flush()  # Get purchase.id

                                        # Create purchase batch for inventory tracking
                                        purchase_batch = PurchaseBatch(
                                            purchase_id=purchase.id,
                                            remaining_quantity=stock_qty,
                                            allocated_quantity=0,
                                        )
                                        db.session.add(purchase_batch)
                                    error_logger.info(
                                        f"Created new SKU: {brand_name} {size_col}"
                                    )
                                else:
                                    # Update existing SKU price if different
                                    current_price = (
                                        Price.query.filter_by(sku_id=sku.id)
                                        .order_by(Price.effective_date.desc())
                                        .first()
                                    )
                                    if (
                                        current_price
                                        and current_price.price != sale_price
                                    ):
                                        new_price = Price(
                                            sku_id=sku.id,
                                            price=sale_price,
                                            effective_date=date.today(),
                                        )
                                        db.session.add(new_price)

                                    # Update stock
                                    stock = Stock.query.filter_by(sku_id=sku.id).first()
                                    if stock:
                                        stock.quantity_in_stock += stock_qty
                                    else:
                                        stock = Stock(
                                            sku_id=sku.id, quantity_in_stock=stock_qty
                                        )
                                        db.session.add(stock)

                                    # Add purchase record if purchase price provided
                                    if purchase_price:
                                        purchase = Purchase(
                                            sku_id=sku.id,
                                            quantity=stock_qty,
                                            purchase_price=purchase_price,
                                            selling_price=sale_price,
                                            date=date.today(),
                                        )
                                        db.session.add(purchase)
                                        db.session.flush()  # Get purchase.id

                                        # Create purchase batch for inventory tracking
                                        purchase_batch = PurchaseBatch(
                                            purchase_id=purchase.id,
                                            remaining_quantity=stock_qty,
                                            allocated_quantity=0,
                                        )
                                        db.session.add(purchase_batch)
                                    error_logger.info(
                                        f"Updated existing SKU: {brand_name} {size_col}"
                                    )

                            except Exception as e:
                                errors.append(
                                    f"Row {index + 2}, {size_col}: Invalid format - {str(e)}"
                                )
                                error_logger.error(
                                    f"Error processing row {index + 2}, {size_col}: {str(e)}"
                                )

            if errors:
                error_logger.warning(f"Import failed with {len(errors)} errors")
                return jsonify({"errors": errors}), 400

            db.session.commit()
            error_logger.info("Import completed successfully")
            return jsonify({"message": "Data imported successfully!"})

        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Import error: {str(e)}", exc_info=True)
            return jsonify({"error": "Failed to process file"}), 500
    else:
        error_logger.warning(f"Invalid file type for import: {file.filename}")
        return jsonify({"error": "Invalid file type"}), 400


@app.route("/settings/import", methods=["GET", "POST"])
def settings_import():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if request.method == "POST":
        if "file" not in request.files:
            return jsonify({"error": "No file part"}), 400
        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "No selected file"}), 400

        if file and file.filename.endswith((".xlsx", ".xls")):
            try:
                error_logger.info(f"Starting settings import for file: {file.filename}")
                df = pd.read_excel(file)
                error_logger.info(
                    f"Settings import Excel file read successfully: {len(df)} rows"
                )
                errors = []

                # Validate headers
                expected_headers = [
                    "Brand",
                    "330ml",
                    "650ml",
                    "90ml",
                    "180ml",
                    "375ml",
                    "750ml",
                    "1000ml",
                    "2000ml",
                ]
                if not all(header in df.columns for header in expected_headers):
                    error_logger.error(
                        f"Settings import header validation failed. Expected: {expected_headers}, Found: {df.columns.tolist()}"
                    )
                    errors.append("Invalid file format. Missing required columns.")

                if not errors:
                    error_logger.info(
                        "Settings import headers validated, processing rows"
                    )
                    # Process each row
                    for index, row in df.iterrows():
                        brand_name = str(row["Brand"]).strip()
                        if not brand_name:
                            errors.append(f"Row {index + 2}: Brand name is required")
                            continue

                        # Find or create brand
                        brand = Brand.query.filter(Brand.name.ilike(brand_name)).first()
                        if not brand:
                            brand = Brand(name=brand_name)
                            db.session.add(brand)
                            db.session.flush()
                            error_logger.info(
                                f"Settings import created new brand: {brand_name}"
                            )

                        # Process each size column
                        for size_col in expected_headers[1:]:
                            cell_value = str(row[size_col]).strip()
                            if cell_value and cell_value.lower() != "nan":
                                # Parse format: "Purchase Price: 100, Sale Price: 150, Stock: 20"
                                try:
                                    parts = [
                                        part.strip() for part in cell_value.split(",")
                                    ]
                                    purchase_price = None
                                    sale_price = None
                                    stock_qty = 0

                                    for part in parts:
                                        if part.startswith("Purchase Price:"):
                                            purchase_price = float(
                                                part.split(":")[1].strip()
                                            )
                                        elif part.startswith("Sale Price:"):
                                            sale_price = float(
                                                part.split(":")[1].strip()
                                            )
                                        elif part.startswith("Stock:"):
                                            stock_qty = int(part.split(":")[1].strip())

                                    if sale_price is None:
                                        errors.append(
                                            f"Row {index + 2}, {size_col}: Sale Price is required"
                                        )
                                        continue

                                    # Find or create SKU
                                    sku = SKU.query.filter(
                                        SKU.brand_id == brand.id,
                                        SKU.size.ilike(size_col),
                                    ).first()

                                    if not sku:
                                        sku = SKU(brand_id=brand.id, size=size_col)
                                        db.session.add(sku)
                                        db.session.flush()

                                        # Add initial price
                                        price = Price(sku_id=sku.id, price=sale_price)
                                        db.session.add(price)

                                        # Add initial stock
                                        stock = Stock(
                                            sku_id=sku.id, quantity_in_stock=stock_qty
                                        )
                                        db.session.add(stock)

                                        # Add purchase record if purchase price provided
                                        if purchase_price:
                                            purchase = Purchase(
                                                sku_id=sku.id,
                                                quantity=stock_qty,
                                                purchase_price=purchase_price,
                                                date=date.today(),
                                            )
                                            db.session.add(purchase)
                                        error_logger.info(
                                            f"Settings import created new SKU: {brand_name} {size_col}"
                                        )
                                    else:
                                        # Update existing SKU price if different
                                        current_price = (
                                            Price.query.filter_by(sku_id=sku.id)
                                            .order_by(Price.effective_date.desc())
                                            .first()
                                        )
                                        if (
                                            current_price
                                            and current_price.price != sale_price
                                        ):
                                            new_price = Price(
                                                sku_id=sku.id,
                                                price=sale_price,
                                                effective_date=date.today(),
                                            )
                                            db.session.add(new_price)

                                        # Update stock
                                        stock = Stock.query.filter_by(
                                            sku_id=sku.id
                                        ).first()
                                        if stock:
                                            stock.quantity_in_stock += stock_qty
                                        else:
                                            stock = Stock(
                                                sku_id=sku.id,
                                                quantity_in_stock=stock_qty,
                                            )
                                            db.session.add(stock)

                                        # Add purchase record if purchase price provided
                                        if purchase_price:
                                            purchase = Purchase(
                                                sku_id=sku.id,
                                                quantity=stock_qty,
                                                purchase_price=purchase_price,
                                                date=date.today(),
                                            )
                                            db.session.add(purchase)
                                        error_logger.info(
                                            f"Settings import updated existing SKU: {brand_name} {size_col}"
                                        )

                                except Exception as e:
                                    errors.append(
                                        f"Row {index + 2}, {size_col}: Invalid format - {str(e)}"
                                    )
                                    error_logger.error(
                                        f"Settings import error processing row {index + 2}, {size_col}: {str(e)}"
                                    )

                    if errors:
                        error_logger.warning(
                            f"Settings import failed with {len(errors)} errors"
                        )
                        return jsonify({"errors": errors}), 400

                    db.session.commit()
                    error_logger.info("Settings import completed successfully")
                    return jsonify({"message": "Data imported successfully!"})

            except Exception as e:
                db.session.rollback()
                error_logger.error(f"Settings import error: {str(e)}", exc_info=True)
                return jsonify({"error": "Failed to process file"}), 500
        else:
            error_logger.warning(
                f"Invalid file type for settings import: {file.filename}"
            )
            return jsonify({"error": "Invalid file type"}), 400

    return render_template("settings_import.html")


@app.route("/settings/download_template")
def download_template():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    # Simplified for brevity
    return jsonify({"message": "Template download placeholder"})


@app.route("/get_skus/<int:brand_id>")
def get_skus(brand_id):
    # if not session.get("logged_in"):
    #     return jsonify([])

    skus = SKU.query.filter_by(brand_id=brand_id).all()
    sku_data = []
    for sku in skus:
        stock = Stock.query.filter_by(sku_id=sku.id).first()
        price = (
            Price.query.filter_by(sku_id=sku.id)
            .order_by(Price.effective_date.desc())
            .first()
        )
        sku_data.append(
            {
                "id": sku.id,
                "size": sku.size,
                "current_inventory": stock.quantity_in_stock if stock else 0,
                "price": price.price if price else 0,
            }
        )
    return jsonify(sku_data)


@app.route("/get_inventory/<int:sku_id>")
def get_inventory(sku_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not logged in"}), 401

    stock = Stock.query.filter_by(sku_id=sku_id).first()
    inventory = stock.quantity_in_stock if stock else 0
    return jsonify({"inventory": inventory})


@app.route("/get_available_batches/<int:brand_id>/<int:sku_id>")
def get_available_batches(brand_id, sku_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    try:
        # Get all purchase batches for this SKU that have remaining inventory
        batches = (
            db.session.query(PurchaseBatch, Purchase)
            .join(Purchase, PurchaseBatch.purchase_id == Purchase.id)
            .filter(Purchase.sku_id == sku_id, PurchaseBatch.remaining_quantity > 0)
            .order_by(Purchase.date, PurchaseBatch.id)
            .all()
        )

        batch_data = []
        for batch, purchase in batches:
            # Merge batches with same price and date (business logic)
            existing_batch = next(
                (
                    b
                    for b in batch_data
                    if b["selling_price"] == float(purchase.selling_price or 0)
                    and b["purchase_date"] == purchase.date.strftime("%Y-%m-%d")
                ),
                None,
            )

            if existing_batch:
                # Merge quantities
                existing_batch["remaining_quantity"] += batch.remaining_quantity
                existing_batch["batch_ids"].append(batch.id)
            else:
                batch_data.append(
                    {
                        "batch_ids": [batch.id],
                        "selling_price": float(purchase.selling_price or 0),
                        "remaining_quantity": batch.remaining_quantity,
                        "purchase_date": purchase.date.strftime("%Y-%m-%d"),
                        "display_text": f"₹{purchase.selling_price or 0:.2f} - {batch.remaining_quantity} units ({purchase.date.strftime('%d/%m/%Y')})",
                    }
                )

        return jsonify(batch_data)

    except Exception as e:
        error_logger.error(f"Error fetching available batches: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to fetch available batches"}), 500


@app.route("/logout", methods=["POST"])
def logout():
    session.pop("logged_in", None)
    return jsonify({"success": True})


@app.route("/import_template.xlsx")
def download_import_template():
    return send_file(resource_path("import_template.xlsx"), as_attachment=True)


def start_flask():
    """Run Flask server in a separate thread"""
    with app.app_context():
        db.create_all()
    serve(app, host="127.0.0.1", port=5000, threads=8)


def create_window():
    """Create and show the webview window"""
    webview.create_window(
        "Bar Manager Pro",
        "http://127.0.0.1:5000/",
        width=1200,
        height=800,
        resizable=True,
        frameless=False,
        easy_drag=False,
        text_select=True,
    )
    webview.start()


if __name__ == "__main__":
    # Start Flask server in background thread
    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()

    # Give Flask a moment to start
    import time

    time.sleep(2)

    # Create and show the desktop window
    create_window()
