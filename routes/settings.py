"""
Settings Routes Blueprint

Handles application settings, brands/SKUs management, backup/restore, and day editing.
"""

from flask import Blueprint, request, jsonify, send_file
from datetime import datetime, date
import os
import logging
import shutil

settings_bp = Blueprint('settings', __name__)
error_logger = logging.getLogger('error')


@settings_bp.route("/settings", methods=["GET", "POST"])
def settings():
    """Get or update application settings."""
    from models import db
    from services import get_or_create_setting, DEFAULT_VAT_PERCENT
    
    setting = get_or_create_setting()
    
    if request.method == "POST":
        try:
            vat_rate_str = request.form.get("vat_rate", "")
            if vat_rate_str:
                vat_rate = float(vat_rate_str)
                if vat_rate < 0 or vat_rate > 100:
                    return jsonify({"error": "VAT rate must be between 0 and 100"}), 400
                setting.vat_rate = vat_rate / 100.0

            low_stock_str = request.form.get("low_stock_threshold", "")
            if low_stock_str:
                low_stock_threshold = int(low_stock_str)
                if low_stock_threshold < 0:
                    return jsonify({"error": "Low stock threshold must be non-negative"}), 400
                setting.low_stock_threshold = low_stock_threshold

            new_pin = request.form.get("login_pin")
            if new_pin:
                if not new_pin.isdigit() or len(new_pin) < 4 or len(new_pin) > 6:
                    return jsonify({"error": "PIN must be 4-6 digits"}), 400
                setting.login_pin = new_pin

            db.session.commit()
            return jsonify({"success": True, "message": "Settings updated successfully"})

        except ValueError:
            return jsonify({"error": "Invalid number format"}), 400
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error updating settings: {str(e)}", exc_info=True)
            return jsonify({"error": "Error updating settings"}), 500

    return jsonify({
        "vat_rate": setting.vat_rate * 100,
        "low_stock_threshold": setting.low_stock_threshold,
        "login_pin": setting.login_pin,
    })


@settings_bp.route("/settings/brands", methods=["GET", "POST"])
def settings_brands():
    """Get or add brands and SKUs."""
    from models import db, Brand, SKU, Price, Stock
    
    if request.method == "POST":
        try:
            brand_name = request.form.get("brand_name", "").strip()
            sku_size = request.form.get("sku_size", "").strip()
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
                    return jsonify({
                        "error": f'SKU "{sku_size}" already exists for brand "{existing_brand.name}"'
                    }), 400

                new_sku = SKU(brand_id=existing_brand.id, size=sku_size)
                db.session.add(new_sku)
                db.session.flush()
                db.session.add(Price(sku_id=new_sku.id, price=initial_price))
                db.session.add(Stock(sku_id=new_sku.id, quantity_in_stock=0))
                db.session.commit()
                return jsonify({
                    "success": True,
                    "message": f'SKU "{sku_size}" added to brand "{existing_brand.name}" successfully',
                })
            else:
                new_brand = Brand(name=brand_name)
                db.session.add(new_brand)
                db.session.flush()
                new_sku = SKU(brand_id=new_brand.id, size=sku_size)
                db.session.add(new_sku)
                db.session.flush()
                db.session.add(Price(sku_id=new_sku.id, price=initial_price))
                db.session.add(Stock(sku_id=new_sku.id, quantity_in_stock=0))
                db.session.commit()
                return jsonify({
                    "success": True,
                    "message": f'Brand "{brand_name}" and SKU "{sku_size}" added successfully',
                })
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error in POST /settings/brands: {str(e)}", exc_info=True)
            return jsonify({"error": "An error occurred while adding the brand/SKU."}), 500

    # GET
    try:
        brands_data = []
        brands = Brand.query.order_by(Brand.name).all()
        for brand in brands:
            skus_data = []
            for sku in brand.skus:
                current_price = Price.query.filter_by(sku_id=sku.id).order_by(Price.effective_date.desc()).first()
                skus_data.append({
                    "id": sku.id,
                    "size": sku.size,
                    "price": float(current_price.price) if current_price else 0,
                })
            brands_data.append({"id": brand.id, "name": brand.name, "skus": skus_data})
        return jsonify(brands_data)
    except Exception as e:
        error_logger.error(f"Error in GET /settings/brands: {str(e)}", exc_info=True)
        return jsonify({"error": "Error fetching brands."}), 500


@settings_bp.route("/settings/brand/delete/<int:brand_id>", methods=["POST"])
def delete_brand(brand_id):
    """Delete a brand and all its SKUs."""
    from models import db, Brand, SKU, Price, Stock, Purchase, Adjustment, Sale
    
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
        return jsonify({
            "success": True,
            "message": f"Brand '{brand.name}' and all its SKUs have been deleted.",
        })
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error deleting brand {brand_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while deleting the brand."}), 500


@settings_bp.route("/settings/sku/delete/<int:sku_id>", methods=["POST"])
def delete_sku(sku_id):
    """Delete a SKU and all related data."""
    from models import db, SKU, Price, Stock, Purchase, Adjustment, Sale
    
    sku = db.session.get(SKU, sku_id)
    if not sku:
        return jsonify({"error": "SKU not found"}), 404

    try:
        Price.query.filter_by(sku_id=sku_id).delete()
        Stock.query.filter_by(sku_id=sku_id).delete()
        Purchase.query.filter_by(sku_id=sku_id).delete()
        Adjustment.query.filter_by(sku_id=sku_id).delete()
        Sale.query.filter_by(sku_id=sku_id).delete()
        brand_name = sku.brand.name
        sku_size = sku.size
        db.session.delete(sku)
        db.session.commit()
        return jsonify({
            "success": True,
            "message": f"SKU '{sku_size}' from brand '{brand_name}' has been deleted.",
        })
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error deleting SKU {sku_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while deleting the SKU."}), 500


@settings_bp.route("/settings/brand/edit/<int:brand_id>", methods=["POST"])
def edit_brand(brand_id):
    """Edit a brand name."""
    from models import db, Brand
    
    brand = db.session.get(Brand, brand_id)
    if not brand:
        return jsonify({"error": "Brand not found"}), 404

    new_name = request.form.get("name", "").strip()
    if not new_name:
        return jsonify({"error": "Brand name cannot be empty"}), 400

    existing_brand = Brand.query.filter(Brand.name.ilike(new_name), Brand.id != brand_id).first()
    if existing_brand:
        return jsonify({"error": f"Brand name '{new_name}' already exists."}), 400

    try:
        brand.name = new_name
        db.session.commit()
        return jsonify({"success": True, "message": f"Brand name updated to '{new_name}'."})
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error editing brand {brand_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while updating the brand."}), 500


@settings_bp.route("/settings/sku/edit/<int:sku_id>", methods=["POST"])
def edit_sku(sku_id):
    """Edit a SKU size and price."""
    from models import db, SKU, Price
    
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
        return jsonify({"error": f"SKU size '{new_size}' already exists for this brand."}), 400

    try:
        sku.size = new_size
        price = Price.query.filter_by(sku_id=sku.id).order_by(Price.effective_date.desc()).first()
        if price and price.price != new_price:
            db.session.add(Price(sku_id=sku.id, price=new_price, effective_date=date.today()))
        elif not price:
            db.session.add(Price(sku_id=sku.id, price=new_price, effective_date=date.today()))
        db.session.commit()
        return jsonify({
            "success": True,
            "message": f"SKU updated to '{new_size}' with price {new_price}.",
        })
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error editing SKU {sku_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "An error occurred while updating the SKU."}), 500


@settings_bp.route("/settings/backup", methods=["GET"])
def backup_database():
    """Download database backup file."""
    from services import get_data_dir
    data_dir = get_data_dir()
    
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


@settings_bp.route("/settings/restore", methods=["POST"])
def restore_database():
    """Restore database from uploaded file."""
    from models import db
    from services import get_data_dir
    data_dir = get_data_dir()
    
    if "restore_file" not in request.files:
        return jsonify({"error": "No restore file provided."}), 400

    file = request.files["restore_file"]
    if file.filename == "" or not (file.filename.endswith(".db") or file.filename.endswith(".sqlite")):
        return jsonify({"error": "Invalid file. Please upload a .db or .sqlite file."}), 400

    try:
        db_path = os.path.join(data_dir, "bar_management.db")
        backup_path = db_path + ".bak"
        new_db_path = db_path + ".new"

        file.save(new_db_path)

        with open(new_db_path, "rb") as f:
            header = f.read(16)
            if not header.startswith(b"SQLite format 3\x00"):
                os.remove(new_db_path)
                return jsonify({"error": "Uploaded file is not a valid SQLite database."}), 400

        db.session.close()
        db.engine.dispose()

        if os.path.exists(db_path):
            os.rename(db_path, backup_path)
        os.rename(new_db_path, db_path)

        return jsonify({"success": True, "message": "Database restored successfully."})

    except Exception as e:
        error_logger.error(f"Error during database restore: {str(e)}", exc_info=True)
        if os.path.exists(backup_path):
            os.rename(backup_path, db_path)
        return jsonify({"error": "Failed to restore database."}), 500


@settings_bp.route("/edit_day/<string:date_str>", methods=["GET"])
def get_day_for_edit(date_str):
    """Get sales data for a specific date for editing."""
    from models import db, Sale, SKU, Brand, Stock, Price
    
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
            stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
            current_inventory = stock.quantity_in_stock if stock else 0
            price_entry = (
                Price.query.filter_by(sku_id=sale.sku_id)
                .filter(Price.effective_date <= sale.date)
                .order_by(Price.effective_date.desc())
                .first()
            )
            historical_selling_price = price_entry.price if price_entry else 0.0

            sales_data.append({
                "sale_id": sale.id,
                "brand_id": sale.sku.brand_id,
                "sku_id": sale.sku_id,
                "quantity": sale.quantity,
                "revenue": float(sale.revenue),
                "selling_price": float(historical_selling_price),
                "current_inventory": current_inventory,
            })
        return jsonify({"sales": sales_data})
    except Exception as e:
        error_logger.error(f"Error fetching sales for edit: {str(e)}", exc_info=True)
        return jsonify({"error": "Error fetching sales data"}), 500


@settings_bp.route("/update_day_sales", methods=["POST"])
def update_day_sales():
    """Update sales for a specific date."""
    from models import db, Sale, Stock
    from services import get_or_create_setting
    
    try:
        data = request.get_json()
        date_str = data.get("date")
        sales_updates = data.get("sales", [])
        
        if not date_str:
            return jsonify({"error": "Date is required"}), 400
        
        sale_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        setting = get_or_create_setting()
        vat_rate = setting.vat_rate
        
        for update in sales_updates:
            sale_id = update.get("sale_id")
            new_quantity = update.get("quantity")
            selling_price = update.get("selling_price")
            
            if not sale_id or new_quantity is None or selling_price is None:
                continue
            
            sale = db.session.get(Sale, sale_id)
            if not sale or sale.date != sale_date:
                continue
            
            old_quantity = sale.quantity
            quantity_diff = new_quantity - old_quantity
            
            # Update stock
            stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
            if stock:
                stock.quantity_in_stock -= quantity_diff
                stock.last_updated = datetime.utcnow()
            
            # Update sale
            sale.quantity = new_quantity
            sale.revenue = selling_price * new_quantity
            sale.vat_amount = sale.revenue * vat_rate
        
        db.session.commit()
        return jsonify({"success": True, "message": "Sales updated successfully"})
        
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error updating sales: {str(e)}", exc_info=True)
        return jsonify({"error": "Error updating sales"}), 500


@settings_bp.route("/settings/sale/delete/<int:sale_id>", methods=["POST"])
def delete_sale(sale_id):
    """Delete a specific sale and restore inventory."""
    from models import db, Sale, Stock
    
    sale = db.session.get(Sale, sale_id)
    if not sale:
        return jsonify({"error": "Sale not found"}), 404
    
    try:
        # Restore stock
        stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
        if stock:
            stock.quantity_in_stock += sale.quantity
            stock.last_updated = datetime.utcnow()
        
        db.session.delete(sale)
        db.session.commit()
        return jsonify({"success": True, "message": "Sale deleted successfully"})
    except Exception as e:
        db.session.rollback()
        error_logger.error(f"Error deleting sale {sale_id}: {str(e)}", exc_info=True)
        return jsonify({"error": "Error deleting sale"}), 500


@settings_bp.route("/download-template", methods=["GET"])
def download_template():
    """Download import template Excel file."""
    from services import resource_path
    template_path = resource_path("templates/import_template.xlsx")
    if os.path.exists(template_path):
        return send_file(template_path, as_attachment=True, download_name="import_template.xlsx")
    return jsonify({"error": "Template file not found"}), 404


@settings_bp.route("/download-template-desktop", methods=["POST"])
def download_template_desktop():
    """Copy import template to Desktop."""
    from services import resource_path
    
    try:
        desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
        if not os.path.isdir(desktop_path):
            return jsonify({"error": "Desktop folder not accessible."}), 400

        template_path = resource_path("templates/import_template.xlsx")
        if not os.path.exists(template_path):
            return jsonify({"error": "Template not found."}), 404

        destination = os.path.join(desktop_path, "import_template.xlsx")
        shutil.copy2(template_path, destination)
        return jsonify({"success": True, "message": "Template saved to Desktop."})
    except Exception as e:
        error_logger.error(f"Error copying template: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to save template."}), 500
