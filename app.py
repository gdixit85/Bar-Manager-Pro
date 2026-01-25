from flask import (
    Flask,
    render_template,
    request,
    session,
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
import sys
from waitress import serve
try:
    import webview
    HAS_WEBVIEW = True
except ImportError:
    HAS_WEBVIEW = False
import threading
import uuid
import glob  # For cleanup
import shutil

APP_AUTHOR = "YourAppName"  # You can change this


DEFAULT_VAT_PERCENT = 10
DEFAULT_LOW_STOCK_THRESHOLD = 10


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

# Config file is placed next to the executable
config_path = os.path.join(data_dir, "config.json")
if not os.path.exists(config_path):
    default_config = {"barName": "Visava Bar", "dashboardTitle": "Dashboard"}
    with open(config_path, "w") as f:
        json.dump(default_config, f, indent=2)


# We will save temporary reports inside the static 'build' folder
# so they are publicly accessible for download.
static_dir = resource_path("build/static")
reports_dir = os.path.join(static_dir, "reports")

if not os.path.exists(reports_dir):
    os.makedirs(reports_dir)


# --- Add this helper function to clean up old reports ---
def cleanup_old_reports():
    """Deletes old .xlsx reports from the temp directory."""
    try:
        error_logger.info("Running cleanup for old reports...")
        files = glob.glob(os.path.join(reports_dir, "*.xlsx"))
        for f in files:
            try:
                os.remove(f)
                error_logger.info(f"Removed old report: {f}")
            except Exception as e:
                error_logger.error(f"Failed to remove report {f}: {e}")
    except Exception as e:
        error_logger.error(f"Report cleanup failed: {e}")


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


def get_or_create_setting():
    setting = Setting.query.first()
    if not setting:
        setting = Setting(
            vat_rate=DEFAULT_VAT_PERCENT / 100.0,
            low_stock_threshold=DEFAULT_LOW_STOCK_THRESHOLD,
            login_pin="1234",
        )
        db.session.add(setting)
        db.session.commit()
    return setting


@app.context_processor
def inject_today_date():
    return {"today_date": date.today().strftime("%Y-%m-%d")}


@app.route("/favicon.ico")
def favicon():
    return "", 204  # No Content


# Route for legacy static files used by Jinja2 templates
@app.route("/jinja_static/<path:filename>")
def jinja_static(filename):
    return send_from_directory(resource_path("static"), filename)


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/login", methods=["POST"])
def login():
    pin = request.form.get("pin")
    access_logger.info(f"Login attempt with PIN")
    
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


def get_dashboard_data():
    today = date.today()
    yesterday = today - timedelta(days=1)
    # Get settings for thresholds
    setting = get_or_create_setting()
    low_stock_threshold = setting.low_stock_threshold
    vat_rate = setting.vat_rate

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


@app.route("/api/config")
def get_config():
    try:
        with open(config_path, "r") as f:
            config_data = json.load(f)
        return jsonify(config_data)
    except FileNotFoundError:
        return jsonify({"error": "Configuration file not found."}), 404
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid configuration file format."}), 500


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

            setting = get_or_create_setting()
            vat_rate = setting.vat_rate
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

                        batch = db.session.get(PurchaseBatch, batch_id)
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
                    first_batch = db.session.get(PurchaseBatch, batch_ids[0])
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
                    # For drafts, store the selected batch IDs
                    try:
                        error_logger.info(
                            f"Attempting to save draft for date {sale_date} with batch_ids {batch_ids}"
                        )
                        if not batch_ids:
                            error_logger.error(
                                "Draft save failed: batch_ids list is empty."
                            )
                            continue

                        first_batch_id = batch_ids[0]
                        batch_obj = db.session.get(PurchaseBatch, first_batch_id)

                        if not batch_obj:
                            error_logger.error(
                                f"Draft save failed: Could not find PurchaseBatch with ID {first_batch_id}."
                            )
                            continue

                        sku_id = batch_obj.purchase.sku_id
                        error_logger.info(
                            f"Draft save: Found SKU ID {sku_id} from batch {first_batch_id}."
                        )

                        draft_sale = DraftSale(
                            date=sale_date,
                            sku_id=sku_id,
                            quantity=quantity,
                            batch_ids_json=json.dumps(batch_ids),
                        )
                        db.session.add(draft_sale)
                        error_logger.info(
                            f"Successfully created DraftSale object for SKU {sku_id}."
                        )
                    except Exception as draft_error:
                        error_logger.error(
                            f"CRITICAL ERROR while creating draft sale object: {draft_error}",
                            exc_info=True,
                        )
                        # We re-raise the exception to be caught by the outer block, which will rollback the session.
                        raise draft_error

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
            batch_ids = json.loads(sale.batch_ids_json) if sale.batch_ids_json else []
            batch_info = None

            if batch_ids:
                # To reconstruct the batch_info, we need the price and remaining quantity.
                # This logic assumes that all batch_ids in a draft belong to the same price variant.
                first_batch_of_variant = db.session.get(PurchaseBatch, batch_ids[0])
                if first_batch_of_variant:
                    purchase = first_batch_of_variant.purchase
                    # Sum the remaining quantities of all batches in the variant
                    total_remaining = (
                        db.session.query(db.func.sum(PurchaseBatch.remaining_quantity))
                        .filter(PurchaseBatch.id.in_(batch_ids))
                        .scalar()
                    )
                    # Fetch the price effective at the time of purchase
                    price_entry = (
                        Price.query.filter_by(sku_id=purchase.sku_id)
                        .filter(Price.effective_date <= purchase.date)
                        .order_by(Price.effective_date.desc())
                        .first()
                    )
                    selling_price = price_entry.price if price_entry else 0

                    batch_info = {
                        "batch_ids": batch_ids,
                        "selling_price": float(selling_price),
                        "remaining_quantity": total_remaining,
                        "purchase_date": purchase.date.strftime("%Y-%m-%d"),
                        "display_text": f"₹{selling_price:.2f} - {total_remaining} units ({purchase.date.strftime('%d/%m/%Y')})",
                    }

            sales_data.append(
                {
                    "brand_id": sale.sku.brand_id,
                    "sku_id": sale.sku_id,
                    "quantity": sale.quantity,
                    "batch_info": batch_info,  # Send the reconstructed batch_info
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

            sku = db.session.get(SKU, sku_id)
            if not sku:
                return jsonify({"error": "Invalid SKU selected"}), 400

            purchase = Purchase(
                date=purchase_date,
                sku_id=sku_id,
                quantity=quantity,
                purchase_price=purchase_price,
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

            # Handle optional selling_price to set price effective from purchase date
            selling_price_str = request.form.get("selling_price")
            if selling_price_str:
                try:
                    selling_price = float(selling_price_str)
                    if selling_price >= 0:
                        # Check for existing price on this date for the SKU
                        existing_price = Price.query.filter_by(
                            sku_id=sku_id, effective_date=purchase_date
                        ).first()
                        if existing_price:
                            # Update existing price if different
                            if existing_price.price != selling_price:
                                existing_price.price = selling_price
                        else:
                            # Create new price entry
                            new_price = Price(
                                sku_id=sku_id,
                                price=selling_price,
                                effective_date=purchase_date,
                            )
                            db.session.add(new_price)
                except ValueError:
                    # Invalid selling_price, skip silently or log
                    pass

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
            }
        )

    return jsonify(purchases_data)


@app.route("/inventory/adjustments", methods=["GET", "POST"])
def inventory_adjustments():
    if request.method == "POST":
        date_str = request.form.get("date")
        sku_id = request.form.get("sku_id")
        batch_id = request.form.get("batch_id")  # Expect batch_id from frontend
        quantity_adjusted_str = request.form.get("quantity_adjusted")
        reason = request.form.get("reason")
        notes = request.form.get("notes")

        if not all([date_str, sku_id, batch_id, quantity_adjusted_str, reason]):
            return (
                jsonify(
                    {"error": "Date, SKU, Batch, quantity, and reason are required"}
                ),
                400,
            )

        try:
            adjustment_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            quantity_to_adjust = int(quantity_adjusted_str)
            batch_id = int(batch_id)

            if quantity_to_adjust == 0:
                return jsonify({"error": "Adjustment quantity cannot be zero"}), 400

            batch = db.session.get(PurchaseBatch, batch_id)
            if not batch:
                return jsonify({"error": "Invalid Batch selected"}), 400

            sku = db.session.get(SKU, sku_id)
            if not sku or batch.purchase.sku_id != sku.id:
                return jsonify({"error": "Batch does not match SKU"}), 400

            if quantity_to_adjust > batch.remaining_quantity:
                return (
                    jsonify(
                        {
                            "error": f"Adjustment quantity ({quantity_to_adjust}) exceeds stock in batch ({batch.remaining_quantity}) for {sku.brand.name} {sku.size}"
                        }
                    ),
                    400,
                )

            # Always record adjustments as a negative number in the Adjustments table
            recorded_adjustment_quantity = -abs(quantity_to_adjust)

            adjustment = Adjustment(
                date=adjustment_date,
                sku_id=sku_id,
                purchase_batch_id=batch_id,
                quantity_adjusted=recorded_adjustment_quantity,
                reason=reason,
                notes=notes,
            )
            db.session.add(adjustment)

            # Deduct from the specific batch
            batch.remaining_quantity -= quantity_to_adjust

            # Update the main stock table as well
            stock = Stock.query.filter_by(sku_id=sku_id).first()
            if stock:
                stock.quantity_in_stock -= quantity_to_adjust

            db.session.commit()
            return jsonify(
                {
                    "success": True,
                    "message": f"Adjustment of {quantity_to_adjust} units for {sku.brand.name} {sku.size} recorded successfully.",
                }
            )

        except ValueError:
            db.session.rollback()
            return jsonify({"error": "Invalid date or number format"}), 400
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error adding adjustment: {str(e)}", exc_info=True)
            return jsonify({"error": "Error adding adjustment"}), 500

    # --- GET Request Logic (to view past adjustments) ---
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
    setting = get_or_create_setting()
    low_stock_threshold = setting.low_stock_threshold

    low_stock_items = []
    stocks = Stock.query.filter(
        Stock.quantity_in_stock < low_stock_threshold, Stock.quantity_in_stock > 0
    ).all()
    for stock in stocks:
        sku = db.session.get(SKU, stock.sku_id)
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
        sku = db.session.get(SKU, stock.sku_id)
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
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    brand_id = request.args.get("brand_id")

    # Query individual purchase batches that have stock remaining
    batches_query = (
        db.session.query(PurchaseBatch)
        .join(Purchase, PurchaseBatch.purchase_id == Purchase.id)
        .join(SKU, Purchase.sku_id == SKU.id)
        .join(Brand, SKU.brand_id == Brand.id)
        .filter(PurchaseBatch.remaining_quantity > 0)
    )

    if brand_id:
        batches_query = batches_query.filter(Brand.id == brand_id)

    batches_query = batches_query.order_by(Brand.name, SKU.size, Purchase.date.desc())

    batches_page = batches_query.paginate(page=page, per_page=per_page, error_out=False)

    inventory_data = []

    # Step 1: Collect all sku_ids from the current page's batches
    sku_ids_on_page = {b.purchase.sku_id for b in batches_page.items}

    # Step 2: Fetch all relevant price history for these SKUs in one query,
    # sorting by effective_date and then by ID to handle same-day changes.
    price_history = {}
    if sku_ids_on_page:
        all_prices = (
            Price.query.filter(Price.sku_id.in_(sku_ids_on_page))
            .order_by(Price.effective_date.asc(), Price.id.asc())
            .all()
        )
        for price in all_prices:
            if price.sku_id not in price_history:
                price_history[price.sku_id] = []
            price_history[price.sku_id].append(price)

    # Get all adjustments and group them by BATCH for efficient lookup
    adjustments_by_batch = {}
    adjustments = (
        db.session.query(
            Adjustment.purchase_batch_id, db.func.sum(Adjustment.quantity_adjusted)
        )
        .group_by(Adjustment.purchase_batch_id)
        .all()
    )
    for batch_id, total_adjusted in adjustments:
        if batch_id:
            adjustments_by_batch[batch_id] = total_adjusted

    for batch in batches_page.items:
        purchase = batch.purchase
        sku = purchase.sku
        brand = sku.brand

        purchase_price = purchase.purchase_price or 0.0

        # Find the correct historical price from the pre-fetched data
        selling_price = 0
        sku_prices = price_history.get(sku.id, [])

        effective_price_entry = None
        # Search backwards from the newest price to find the first one that's effective
        for price_entry in reversed(sku_prices):
            if price_entry.effective_date <= purchase.date:
                effective_price_entry = price_entry
                break  # Found the latest effective price, so we can stop

        # If no price was effective at the time (backdated purchase),
        # fall back to the very first price ever set.
        if not effective_price_entry and sku_prices:
            effective_price_entry = sku_prices[0]

        if effective_price_entry:
            selling_price = effective_price_entry.price

        remaining_quantity = batch.remaining_quantity
        total_adjustments = adjustments_by_batch.get(
            batch.id, 0
        )  # Get adjustments for this specific batch

        inventory_data.append(
            {
                "brand_name": brand.name,
                "sku_size": sku.size,
                "current_stock": remaining_quantity,
                "unit_price": float(selling_price),
                "value": float(remaining_quantity * selling_price),
                "purchase_price": float(purchase_price),
                "purchase_value": float(remaining_quantity * purchase_price),
                "purchase_date": purchase.date.strftime("%Y-%m-%d"),
                "last_updated": (
                    batch.updated_at.strftime("%Y-%m-%d %H:%M:%S")
                    if batch.updated_at
                    else "N/A"
                ),
                "adjustments": total_adjustments,
            }
        )

    # For summary stats, we need to query all batches, not just the current page
    all_batches_query = (
        db.session.query(PurchaseBatch)
        .join(Purchase, PurchaseBatch.purchase_id == Purchase.id)
        .join(SKU, Purchase.sku_id == SKU.id)
        .join(Brand, SKU.brand_id == Brand.id)
        .filter(PurchaseBatch.remaining_quantity > 0)
    )
    if brand_id:
        all_batches_query = all_batches_query.filter(Brand.id == brand_id)

    all_batches = all_batches_query.all()
    total_purchase_value = sum(
        (b.purchase.purchase_price or 0.0) * b.remaining_quantity for b in all_batches
    )
    total_items = sum(b.remaining_quantity for b in all_batches)

    # Calculate low stock count based on SKU totals
    setting = Setting.query.first()
    low_stock_threshold = setting.low_stock_threshold if setting else 10

    # This is a bit inefficient, but necessary to get the correct low stock count by SKU
    sku_stock_totals = {}
    for batch in all_batches:
        sku_id = batch.purchase.sku_id
        if sku_id not in sku_stock_totals:
            sku_stock_totals[sku_id] = 0
        sku_stock_totals[sku_id] += batch.remaining_quantity

    low_stock_count = sum(
        1
        for total in sku_stock_totals.values()
        if total < low_stock_threshold and total > 0
    )

    return jsonify(
        {
            "inventory_data": inventory_data,
            "total_value": float(total_purchase_value),
            "total_items": total_items,
            "low_stock_count": low_stock_count,
            "low_stock_threshold": low_stock_threshold,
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

    if request.method == "POST" or (
        request.method == "GET" and request.args.get("month")
    ):
        month_str = request.form.get("month") or request.args.get("month")
        if not month_str:
            return jsonify({"error": "Please select a month"}), 400

        try:
            year, month = map(int, month_str.split("-"))
            # --- THIS IS THE NEW LOGIC ---
            # 1. Create a filename
            filename = f"{month:02d}-{year}-revenue-report.xlsx"

            # 2. Get user's desktop path
            desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
            reports_dir = os.path.join(desktop_path, "Reports")
            if not os.path.exists(reports_dir):
                os.makedirs(reports_dir)

            # 3. Define the full system path to save the file
            save_path = os.path.join(reports_dir, filename)

            # 4. Call the generator function
            generate_monthly_report(year, month, save_path)

            # 5. Return a success message with the path
            return jsonify(
                {
                    "success": True,
                    "message": f"Report saved to your Desktop as {filename}",
                }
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


def generate_monthly_report(year, month, save_path):
    """Generate a multi-sheet Excel report and save it to save_path."""
    month_start = date(year, month, 1)
    next_month = month_start.replace(day=28) + timedelta(days=4)
    month_end = next_month - timedelta(days=next_month.day)

    # --- Data Fetching ---
    # 1. Monthly Summary Data
    monthly_summary = (
        db.session.query(
            db.func.sum(Sale.revenue).label("total_revenue"),
            db.func.sum(Sale.vat_amount).label("total_vat"),
        )
        .filter(Sale.date.between(month_start, month_end))
        .first()
    )

    # 2. Detailed Daily Sales Data
    daily_sales_query = (
        db.session.query(
            Sale.date,
            Brand.name.label("brand"),
            SKU.size.label("sku"),
            Sale.quantity,
            Sale.revenue,
            Sale.vat_amount,
        )
        .join(SKU, Sale.sku_id == SKU.id)
        .join(Brand, SKU.brand_id == Brand.id)
        .filter(Sale.date.between(month_start, month_end))
        .order_by(Sale.date)
    )

    # Execute the query and pass the results to the DataFrame constructor
    daily_sales_results = daily_sales_query.all()
    df_daily_sales = pd.DataFrame(daily_sales_results)

    # --- Excel File Generation ---
    with pd.ExcelWriter(save_path, engine="openpyxl") as writer:
        # --- Sheet 1: Monthly Summary ---
        summary_data = {
            "Metric": ["Total Revenue", "Total VAT"],
            "Amount": [
                float(monthly_summary.total_revenue or 0),
                float(monthly_summary.total_vat or 0),
            ],
        }
        df_summary = pd.DataFrame(summary_data)
        df_summary.to_excel(writer, sheet_name="Monthly Summary", index=False)

        # --- Subsequent Sheets: Detailed Daily Sales ---
        if not df_daily_sales.empty:
            # Ensure the 'date' column is in datetime format
            df_daily_sales["date"] = pd.to_datetime(df_daily_sales["date"])
            # Group sales by date
            grouped_sales = df_daily_sales.groupby(df_daily_sales["date"].dt.date)

            for sale_date, sales_for_day in grouped_sales:
                sheet_name = sale_date.strftime("%Y-%m-%d")
                # Drop the original date column as it's now the sheet name
                sales_for_day = sales_for_day.drop(columns=["date"]).reset_index(
                    drop=True
                )

                # Calculate totals for the day
                total_daily_revenue = sales_for_day["revenue"].sum()
                total_daily_vat = sales_for_day["vat_amount"].sum()

                # Create a totals row to append
                totals_row = pd.DataFrame(
                    {
                        "brand": [""],
                        "sku": [""],
                        "quantity": [""],
                        "revenue": [total_daily_revenue],
                        "vat_amount": [total_daily_vat],
                    }
                )

                # Add an empty row for spacing
                empty_row = pd.DataFrame(
                    [["", "", "", "", ""]], columns=sales_for_day.columns
                )

                # Append the empty row and the totals row
                sales_for_day = pd.concat(
                    [sales_for_day, empty_row, totals_row], ignore_index=True
                )

                sales_for_day.to_excel(writer, sheet_name=sheet_name, index=False)

    # No return value is needed as the file is saved directly
    pass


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
                cache.delete_memoized(get_brands)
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
                cache.delete_memoized(get_brands)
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

    brand = db.session.get(Brand, brand_id)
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
        cache.delete_memoized(get_brands)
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

    sku = db.session.get(SKU, sku_id)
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
        cache.delete_memoized(get_brands)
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

    brand = db.session.get(Brand, brand_id)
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
        cache.delete_memoized(get_brands)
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

    sku = db.session.get(SKU, sku_id)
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
        new_pin = request.form.get("login_pin")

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
            
            # Validate PIN if provided
            if new_pin:
                if not new_pin.isdigit() or len(new_pin) < 4 or len(new_pin) > 6:
                    return jsonify({"error": "PIN must be 4-6 digits"}), 400

        except ValueError:
            return jsonify({"error": "Invalid input values"}), 400

        setting = Setting.query.first()
        if setting:
            setting.vat_rate = vat_rate / 100
            setting.low_stock_threshold = low_stock_threshold
            if new_pin:
                setting.login_pin = new_pin
            setting.updated_at = datetime.utcnow()
        else:
            setting = Setting(
                vat_rate=vat_rate / 100, 
                low_stock_threshold=low_stock_threshold,
                login_pin=new_pin if new_pin else "1234"
            )
            db.session.add(setting)

        db.session.commit()
        return jsonify({"success": True, "message": f"Settings updated successfully"})

    setting = get_or_create_setting()

    return jsonify(
        {
            "vat_rate": setting.vat_rate * 100,
            "low_stock_threshold": setting.low_stock_threshold,
            "login_pin": setting.login_pin,
        }
    )


@app.route("/settings/backup", methods=["GET"])
def backup_database():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401
    try:
        db_path = os.path.join(data_dir, "bar_management.db")
        if not os.path.exists(db_path):
            return jsonify({"error": "Database file not found."}), 404

        return send_file(
            db_path,
            as_attachment=True,
            download_name=f"bar_management_backup_{date.today().strftime('%Y_%m_%d')}.db",
            mimetype="application/x-sqlite3",
        )
    except Exception as e:
        error_logger.error(f"Error during database backup: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to create backup."}), 500


@app.route("/settings/restore", methods=["POST"])
def restore_database():
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not authenticated"}), 401

    if "restore_file" not in request.files:
        return jsonify({"error": "No restore file provided."}), 400

    file = request.files["restore_file"]

    if file.filename == "" or not (
        file.filename.endswith(".db") or file.filename.endswith(".sqlite")
    ):
        return (
            jsonify({"error": "Invalid file. Please upload a .db or .sqlite file."}),
            400,
        )

    try:
        # It's safer to save the new file and then replace the old one
        db_path = os.path.join(data_dir, "bar_management.db")
        backup_path = db_path + ".bak"
        new_db_path = db_path + ".new"

        file.save(new_db_path)

        # Optional: Add a simple validation check to see if it's a SQLite file
        with open(new_db_path, "rb") as f:
            header = f.read(16)
            if not header.startswith(b"SQLite format 3\x00"):
                os.remove(new_db_path)
                return (
                    jsonify({"error": "Uploaded file is not a valid SQLite database."}),
                    400,
                )

        # Close the current database connection before replacing the file
        db.session.close()
        db.engine.dispose()

        # Create a backup of the current database before replacing
        if os.path.exists(db_path):
            os.rename(db_path, backup_path)

        # Replace the old database with the new one
        os.rename(new_db_path, db_path)

        # The app will need to be re-initialized or restarted to use the new DB.
        # For now, we'll just return success and the client will reload.
        return jsonify({"success": True, "message": "Database restored successfully."})

    except Exception as e:
        error_logger.error(f"Error during database restore: {str(e)}", exc_info=True)
        # Attempt to restore the backup if something went wrong
        if os.path.exists(backup_path):
            os.rename(backup_path, db_path)
        return jsonify({"error": "Failed to restore database."}), 500


@app.route("/edit_day/<string:date_str>", methods=["GET"])
def get_day_for_edit(date_str):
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
            # Correctly fetch the live total inventory from the Stock table
            stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
            current_inventory = stock.quantity_in_stock if stock else 0

            # Get the historical price that was effective at the time of the original sale
            price_entry = (
                Price.query.filter_by(sku_id=sale.sku_id)
                .filter(Price.effective_date <= sale.date)
                .order_by(Price.effective_date.desc())
                .first()
            )
            historical_selling_price = price_entry.price if price_entry else 0.0

            sales_data.append(
                {
                    "sale_id": sale.id,
                    "brand_id": sale.sku.brand_id,
                    "sku_id": sale.sku_id,
                    "quantity": sale.quantity,
                    "revenue": float(sale.revenue),
                    # This is the price from the original sale
                    "selling_price": float(historical_selling_price),
                    # This is the live, current inventory for validation
                    "current_inventory": current_inventory,
                }
            )
        return jsonify({"sales": sales_data})
    except Exception as e:
        error_logger.error(f"Error fetching sales for edit: {str(e)}", exc_info=True)
        return jsonify({"error": "Error fetching sales data"}), 500


@app.route("/update_day_sales", methods=["POST"])
def update_day_sales():
    try:
        data = request.get_json()
        date_str = data.get("date")
        updates = data.get("updates", [])
        new_sales = data.get("newSales", [])

        if not date_str:
            return jsonify({"error": "Date is required"}), 400

        sale_date = datetime.strptime(date_str, "%Y-%m-%d").date()

        setting = Setting.query.first()
        vat_rate = setting.vat_rate if setting else 0.10

        # 1. Handle updates to existing sales
        for update in updates:
            sale_id = update.get("sale_id")
            new_quantity = int(update.get("quantity"))

            sale = db.session.get(Sale, sale_id)
            if not sale:
                continue

            old_quantity = sale.quantity
            quantity_diff = new_quantity - old_quantity

            if quantity_diff == 0:
                continue

            stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
            if not stock:
                db.session.rollback()
                return (
                    jsonify(
                        {"error": f"No stock record found for SKU ID {sale.sku_id}"}
                    ),
                    400,
                )

            if quantity_diff > 0:  # INCREASE in sale quantity
                if stock.quantity_in_stock < quantity_diff:
                    db.session.rollback()
                    return (
                        jsonify(
                            {
                                "error": f"Insufficient stock for {sale.sku.brand.name} {sale.sku.size}. Required: {quantity_diff}, Available: {stock.quantity_in_stock}"
                            }
                        ),
                        400,
                    )

                # Decrease stock from the oldest batches first
                batches = (
                    PurchaseBatch.query.join(Purchase)
                    .filter(
                        Purchase.sku_id == sale.sku_id,
                        PurchaseBatch.remaining_quantity > 0,
                    )
                    .order_by(Purchase.date)
                    .all()
                )
                temp_diff = quantity_diff
                for batch in batches:
                    if temp_diff == 0:
                        break
                    take = min(temp_diff, batch.remaining_quantity)
                    batch.remaining_quantity -= take
                    temp_diff -= take
            else:  # DECREASE in sale quantity
                # Return stock to the newest batch first
                batch_to_return_to = (
                    PurchaseBatch.query.join(Purchase)
                    .filter(Purchase.sku_id == sale.sku_id)
                    .order_by(Purchase.date.desc())
                    .first()
                )
                if batch_to_return_to:
                    batch_to_return_to.remaining_quantity += abs(quantity_diff)
                else:
                    error_logger.warning(
                        f"Could not find any batch for SKU {sale.sku_id} to return stock to."
                    )

            stock.quantity_in_stock -= quantity_diff
            stock.last_updated = datetime.utcnow()

            price_entry = (
                Price.query.filter_by(sku_id=sale.sku_id)
                .filter(Price.effective_date <= sale.date)
                .order_by(Price.effective_date.desc())
                .first()
            )
            historical_price = price_entry.price if price_entry else 0.0

            sale.quantity = new_quantity
            sale.revenue = historical_price * new_quantity
            sale.vat_amount = sale.revenue * vat_rate

        # 2. Handle newly added sales
        for new_sale_data in new_sales:
            sku_id = new_sale_data.get("sku_id")
            quantity = int(new_sale_data.get("quantity"))

            if not sku_id or quantity <= 0:
                continue

            stock = Stock.query.filter_by(sku_id=sku_id).first()
            sku = db.session.get(SKU, sku_id)
            if not stock or not sku:
                db.session.rollback()
                return jsonify({"error": f"Invalid SKU ID {sku_id} in new sales."}), 400

            if stock.quantity_in_stock < quantity:
                db.session.rollback()
                return (
                    jsonify(
                        {
                            "error": f"Insufficient stock for {sku.brand.name} {sku.size}. Required: {quantity}, Available: {stock.quantity_in_stock}"
                        }
                    ),
                    400,
                )

            # Decrease stock from oldest batches
            batches = (
                PurchaseBatch.query.join(Purchase)
                .filter(Purchase.sku_id == sku_id, PurchaseBatch.remaining_quantity > 0)
                .order_by(Purchase.date)
                .all()
            )
            temp_qty = quantity
            for batch in batches:
                if temp_qty == 0:
                    break
                take = min(temp_qty, batch.remaining_quantity)
                batch.remaining_quantity -= take
                temp_qty -= take

            stock.quantity_in_stock -= quantity
            stock.last_updated = datetime.utcnow()

            price_entry = (
                Price.query.filter_by(sku_id=sku_id)
                .filter(Price.effective_date <= sale_date)
                .order_by(Price.effective_date.desc())
                .first()
            )
            historical_price = price_entry.price if price_entry else 0.0

            revenue = historical_price * quantity
            vat_amount = revenue * vat_rate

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
        return (
            jsonify({"error": "Invalid quantity format. Please use whole numbers."}),
            400,
        )
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error updating day sales: {str(e)}", exc_info=True)
        return (
            jsonify({"error": "An unexpected error occurred while updating sales."}),
            500,
        )


@app.route("/delete_sale/<int:sale_id>", methods=["POST"])
def delete_sale(sale_id):
    # if not session.get("logged_in"):
    #     return jsonify({"error": "Not logged in"}), 401

    try:
        sale = db.session.get(Sale, sale_id)
        if sale:
            # Return quantity to batches (simplified - return to first available batch)
            # In a real system, you'd track which specific batches were allocated to this sale
            first_batch = (
                PurchaseBatch.query.filter(
                    PurchaseBatch.purchase.has(sku_id=sale.sku_id)
                )
                .order_by(PurchaseBatch.id)
                .first()
            )

            if first_batch:
                first_batch.remaining_quantity += sale.quantity
                first_batch.allocated_quantity -= sale.quantity
                first_batch.updated_at = datetime.utcnow()

            # Update total stock
            stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
            if stock:
                stock.quantity_in_stock += sale.quantity
                stock.last_updated = datetime.utcnow()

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
            df = pd.read_excel(file, sheet_name=0)
            df = df.fillna("")
            headers = df.columns.tolist()
            rows = df.head(20).to_dict(orient="records")
            error_logger.info(
                f"Preview successful for {file.filename}: {len(headers)} headers, {len(rows)} rows"
            )
            return jsonify({"headers": headers, "rows": rows})
        except Exception as e:
            error_logger.error(
                f"Preview error for {file.filename}: {str(e)}", exc_info=True
            )
            return jsonify({"error": f"Failed to preview file: {str(e)}"}), 500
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
                "Purchase Date",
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

                    # Get purchase date, with fallback to today
                    purchase_date = date.today()
                    if "Purchase Date" in row and pd.notna(row["Purchase Date"]):
                        try:
                            purchase_date = pd.to_datetime(row["Purchase Date"]).date()
                        except (ValueError, TypeError):
                            errors.append(
                                f"Row {index + 2}: Invalid Purchase Date format. Please use YYYY-MM-DD."
                            )
                            continue

                    # Find or create brand
                    brand = Brand.query.filter(Brand.name.ilike(brand_name)).first()
                    if not brand:
                        brand = Brand(name=brand_name)
                        db.session.add(brand)
                        db.session.flush()
                        error_logger.info(f"Created new brand: {brand_name}")

                    # Process each size column
                    for size_col in expected_headers[
                        2:
                    ]:  # Skip Brand and Purchase Date
                        if (
                            size_col == "Purchase Date"
                        ):  # Safeguard to prevent processing date column
                            continue

                        if pd.isna(row[size_col]) or str(row[size_col]).strip() == "":
                            continue

                        cell_value = str(row[size_col]).strip()
                        if cell_value:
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
                                    price = Price(
                                        sku_id=sku.id,
                                        price=sale_price,
                                        effective_date=purchase_date,
                                    )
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
                                            date=purchase_date,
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
                                            effective_date=purchase_date,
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
                                            date=purchase_date,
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
                    "Purchase Date",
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

                        # Get purchase date, with fallback to today
                        purchase_date = date.today()
                        if "Purchase Date" in row and pd.notna(row["Purchase Date"]):
                            try:
                                # Pandas often reads dates as timestamps, so we convert
                                purchase_date = pd.to_datetime(
                                    row["Purchase Date"]
                                ).date()
                            except (ValueError, TypeError):
                                errors.append(
                                    f"Row {index + 2}: Invalid Purchase Date format. Please use YYYY-MM-DD."
                                )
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
                        for size_col in expected_headers[
                            2:
                        ]:  # Skip Brand and Purchase Date
                            if (
                                size_col == "Purchase Date"
                            ):  # Safeguard to prevent processing date column
                                continue

                            if (
                                pd.isna(row[size_col])
                                or str(row[size_col]).strip() == ""
                            ):
                                continue

                            cell_value = str(row[size_col]).strip()
                            if cell_value:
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
                                        price = Price(
                                            sku_id=sku.id,
                                            price=sale_price,
                                            effective_date=purchase_date,
                                        )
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
                                                date=purchase_date,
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
                                                effective_date=purchase_date,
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
                                                date=purchase_date,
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

        # This dictionary will group batches by their purchase date
        grouped_batches = {}

        for batch, purchase in batches:
            purchase_date_str = purchase.date.strftime("%Y-%m-%d")
            if purchase_date_str not in grouped_batches:
                # Find the selling price effective at the time of purchase
                price_entry = (
                    Price.query.filter_by(sku_id=sku_id)
                    .filter(Price.effective_date <= purchase.date)
                    .order_by(Price.effective_date.desc())
                    .first()
                )
                selling_price = price_entry.price if price_entry else 0

                grouped_batches[purchase_date_str] = {
                    "batch_ids": [],
                    "remaining_quantity": 0,
                    "selling_price": float(selling_price),
                }

            grouped_batches[purchase_date_str]["batch_ids"].append(batch.id)
            grouped_batches[purchase_date_str][
                "remaining_quantity"
            ] += batch.remaining_quantity

        # Now, format the grouped data for the response
        batch_data = []
        for purchase_date_str, data in grouped_batches.items():
            purchase_date_obj = datetime.strptime(purchase_date_str, "%Y-%m-%d").date()
            batch_data.append(
                {
                    "batch_ids": data["batch_ids"],
                    "selling_price": data["selling_price"],
                    "remaining_quantity": data["remaining_quantity"],
                    "purchase_date": purchase_date_str,
                    "display_text": f"₹{data['selling_price']:.2f} - {data['remaining_quantity']} units ({purchase_date_obj.strftime('%d/%m/%Y')})",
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


@app.route("/download-template-desktop", methods=["POST"])
def download_template_desktop():
    try:
        desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")

        if not os.path.isdir(desktop_path):
            return jsonify({"error": "Desktop directory not found."}), 404

        source_path = resource_path("import_template.xlsx")
        destination_path = os.path.join(desktop_path, "import_template.xlsx")

        shutil.copy(source_path, destination_path)

        return jsonify({"success": True, "message": "Template saved to your Desktop."})
    except Exception as e:
        error_logger.error(f"Error saving template to desktop: {str(e)}", exc_info=True)
        return jsonify({"error": "Could not save file to Desktop."}), 500


@app.route("/export-report", methods=["POST"])
def export_report():
    try:
        data = request.get_json()
        report_data = data.get("reportData")
        report_type = data.get("reportType")
        start_date = data.get("startDate")
        end_date = data.get("endDate")

        if not report_data:
            return jsonify({"error": "No data to export."}), 400

        desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
        reports_dir = os.path.join(desktop_path, "Reports")
        if not os.path.exists(reports_dir):
            os.makedirs(reports_dir)

        filename = f"{report_type}_report_{start_date}_to_{end_date}.csv"
        save_path = os.path.join(reports_dir, filename)

        df = pd.DataFrame(report_data)
        df.to_csv(save_path, index=False)

        return jsonify(
            {"success": True, "message": f"Report saved to Desktop/Reports/{filename}"}
        )
    except Exception as e:
        error_logger.error(f"Error exporting report: {str(e)}", exc_info=True)
        return jsonify({"error": "Could not save report."}), 500


def start_flask():
    """Run Flask server in a separate thread"""
    with app.app_context():
        db.create_all()
        
        # --- Auto-migration for login_pin ---
        try:
            with db.engine.connect() as conn:
                # Check if column exists
                from sqlalchemy import text
                result = conn.execute(text("PRAGMA table_info(settings)"))
                columns = [row[1] for row in result]
                if 'login_pin' not in columns:
                    print("Migrating database: Adding login_pin column...")
                    conn.execute(text('ALTER TABLE settings ADD COLUMN login_pin VARCHAR(6) DEFAULT "1234"'))
                    conn.commit()
                    print("Migration successful.")
        except Exception as e:
            print(f"Migration warning: {e}")
        # ------------------------------------
    serve(app, host="127.0.0.1", port=5000, threads=8)


def create_window():
    """Create and show the webview window"""
    if not HAS_WEBVIEW:
        print("Webview not available. Run in browser at http://127.0.0.1:5000/")
        return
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
    # --- ADD THIS LINE ---
    # Run cleanup on start to remove any old reports
    cleanup_old_reports()

    # Start Flask server in background thread
    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()

    # Give Flask a moment to start
    import time

    time.sleep(2)

    # Create and show the desktop window
    create_window()
