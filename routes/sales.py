"""
Sales Routes Blueprint

Handles sales data entry, draft sales, and batch/inventory lookups.
"""

from flask import Blueprint, request, jsonify, render_template
from datetime import datetime, date
import json
import logging

sales_bp = Blueprint('sales', __name__)
error_logger = logging.getLogger('error')


@sales_bp.route("/data_entry", methods=["GET", "POST"])
def data_entry():
    """Handle sales data entry - save drafts or finalize sales."""
    from models import db, Brand, Sale, DraftSale, PurchaseBatch, Stock
    from services import get_or_create_setting
    
    if request.method == "POST":
        sale_date_str = request.form.get("sale_date")
        if not sale_date_str:
            return jsonify({"error": "Date is required"}), 400

        sale_date = datetime.strptime(sale_date_str, "%Y-%m-%d").date()

        if sale_date > date.today():
            return jsonify({"error": "Cannot make sales entries for a future date."}), 400

        # Prevent any new entries if the date is already finalized
        existing_finalized = Sale.query.filter_by(date=sale_date).first()
        if existing_finalized:
            return jsonify({
                "error": "This date has been finalized. No new sales can be added. Please use the Edit Day feature for changes."
            }), 400

        batch_ids_list = request.form.getlist("batch_ids")
        selling_prices = request.form.getlist("selling_price")
        quantities = request.form.getlist("quantity")

        if not batch_ids_list or not selling_prices or not quantities:
            return jsonify({"error": "At least one complete entry is required"}), 400

        try:
            # Clear existing drafts for the day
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

                # Calculate revenue
                revenue = selling_price * quantity
                vat_amount = revenue * vat_rate

                if is_finalizing:
                    # Allocate quantity from available batches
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
                        return jsonify({
                            "error": f"Insufficient inventory for batch in row {i+1}. Available: {allocated_quantity}"
                        }), 400

                    # Update total stock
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
                        if not batch_ids:
                            continue

                        first_batch_id = batch_ids[0]
                        batch_obj = db.session.get(PurchaseBatch, first_batch_id)

                        if not batch_obj:
                            continue

                        sku_id = batch_obj.purchase.sku_id

                        draft_sale = DraftSale(
                            date=sale_date,
                            sku_id=sku_id,
                            quantity=quantity,
                            batch_ids_json=json.dumps(batch_ids),
                        )
                        db.session.add(draft_sale)
                    except Exception as draft_error:
                        error_logger.error(
                            f"Error creating draft sale: {draft_error}", exc_info=True
                        )
                        raise draft_error

                total_items += quantity
                total_revenue += revenue

            db.session.commit()

            if is_finalizing:
                message = f"Day finalized: {total_items} items sold, total revenue ₹{total_revenue:.2f}"
            else:
                message = f"Draft saved: {total_items} items recorded."

            return jsonify({"success": True, "message": message})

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


@sales_bp.route("/get_draft_sales/<string:date_str>")
def get_draft_sales(date_str):
    """Get draft sales for a specific date."""
    from models import db, DraftSale, PurchaseBatch, Price
    
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        draft_sales = DraftSale.query.filter_by(date=target_date).all()

        sales_data = []
        for sale in draft_sales:
            batch_ids = json.loads(sale.batch_ids_json) if sale.batch_ids_json else []
            batch_info = None

            if batch_ids:
                first_batch_of_variant = db.session.get(PurchaseBatch, batch_ids[0])
                if first_batch_of_variant:
                    purchase = first_batch_of_variant.purchase
                    total_remaining = (
                        db.session.query(db.func.sum(PurchaseBatch.remaining_quantity))
                        .filter(PurchaseBatch.id.in_(batch_ids))
                        .scalar()
                    )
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

            sales_data.append({
                "brand_id": sale.sku.brand_id,
                "sku_id": sale.sku_id,
                "quantity": sale.quantity,
                "batch_info": batch_info,
            })
        return jsonify(sales_data)
    except ValueError:
        return jsonify({"error": "Invalid date format"}), 400
    except Exception as e:
        error_logger.error(f"Error fetching draft sales: {str(e)}", exc_info=True)
        return jsonify({"error": "Error fetching draft sales"}), 500


@sales_bp.route("/get_skus/<int:brand_id>")
def get_skus(brand_id):
    """Get SKUs for a specific brand with stock and price info."""
    from models import SKU, Stock, Price
    
    skus = SKU.query.filter_by(brand_id=brand_id).all()
    sku_data = []
    for sku in skus:
        stock = Stock.query.filter_by(sku_id=sku.id).first()
        price = (
            Price.query.filter_by(sku_id=sku.id)
            .order_by(Price.effective_date.desc())
            .first()
        )
        sku_data.append({
            "id": sku.id,
            "size": sku.size,
            "current_inventory": stock.quantity_in_stock if stock else 0,
            "price": price.price if price else 0,
        })
    return jsonify(sku_data)


@sales_bp.route("/get_inventory/<int:sku_id>")
def get_inventory(sku_id):
    """Get inventory count for a specific SKU."""
    from models import Stock
    
    stock = Stock.query.filter_by(sku_id=sku_id).first()
    inventory = stock.quantity_in_stock if stock else 0
    return jsonify({"inventory": inventory})


@sales_bp.route("/get_available_batches/<int:brand_id>/<int:sku_id>")
def get_available_batches(brand_id, sku_id):
    """Get available batches for a SKU, grouped by purchase date."""
    from models import db, Purchase, PurchaseBatch, Price
    
    try:
        batches = (
            db.session.query(PurchaseBatch, Purchase)
            .join(Purchase, PurchaseBatch.purchase_id == Purchase.id)
            .filter(Purchase.sku_id == sku_id, PurchaseBatch.remaining_quantity > 0)
            .order_by(Purchase.date, PurchaseBatch.id)
            .all()
        )

        grouped_batches = {}

        for batch, purchase in batches:
            purchase_date_str = purchase.date.strftime("%Y-%m-%d")
            if purchase_date_str not in grouped_batches:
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
            grouped_batches[purchase_date_str]["remaining_quantity"] += batch.remaining_quantity

        batch_data = []
        for purchase_date_str, data in grouped_batches.items():
            purchase_date_obj = datetime.strptime(purchase_date_str, "%Y-%m-%d").date()
            batch_data.append({
                "batch_ids": data["batch_ids"],
                "selling_price": data["selling_price"],
                "remaining_quantity": data["remaining_quantity"],
                "purchase_date": purchase_date_str,
                "display_text": f"₹{data['selling_price']:.2f} - {data['remaining_quantity']} units ({purchase_date_obj.strftime('%d/%m/%Y')})",
            })

        return jsonify(batch_data)

    except Exception as e:
        error_logger.error(f"Error fetching available batches: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to fetch available batches"}), 500
