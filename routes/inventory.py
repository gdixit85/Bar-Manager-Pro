"""
Inventory Routes Blueprint

Handles purchases, adjustments, inventory reports, and inventory summary.
"""

from flask import Blueprint, request, jsonify
from datetime import datetime, date, timedelta
import logging

inventory_bp = Blueprint('inventory', __name__)
error_logger = logging.getLogger('error')


@inventory_bp.route("/inventory/purchases", methods=["GET", "POST"])
def inventory_purchases():
    """Handle inventory purchases - add new or list existing."""
    from models import db, SKU, Brand, Purchase, PurchaseBatch, Stock, Price
    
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
                        return jsonify({"error": "Expiry date must be in the future"}), 400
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
            db.session.flush()

            purchase_batch = PurchaseBatch(
                purchase_id=purchase.id,
                remaining_quantity=quantity,
                allocated_quantity=0,
            )
            db.session.add(purchase_batch)

            # Handle optional selling_price
            selling_price_str = request.form.get("selling_price")
            if selling_price_str:
                try:
                    selling_price = float(selling_price_str)
                    if selling_price >= 0:
                        existing_price = Price.query.filter_by(
                            sku_id=sku_id, effective_date=purchase_date
                        ).first()
                        if existing_price:
                            if existing_price.price != selling_price:
                                existing_price.price = selling_price
                        else:
                            new_price = Price(
                                sku_id=sku_id,
                                price=selling_price,
                                effective_date=purchase_date,
                            )
                            db.session.add(new_price)
                except ValueError:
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
            return jsonify({
                "success": True,
                "message": f"Purchase of {quantity} units of {sku.brand.name} {sku.size} added successfully",
            })

        except ValueError:
            return jsonify({"error": "Invalid date or number format"}), 400
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error adding purchase: {str(e)}", exc_info=True)
            return jsonify({"error": "Error adding purchase"}), 500

    # GET: Return list of purchases
    purchases_data = []
    from models import Purchase, SKU, Brand
    purchases = (
        Purchase.query.join(SKU).join(Brand).order_by(Purchase.date.desc()).all()
    )

    for purchase in purchases:
        purchases_data.append({
            "date": purchase.date.strftime("%Y-%m-%d"),
            "brand": purchase.sku.brand.name,
            "sku": purchase.sku.size,
            "quantity": purchase.quantity,
            "purchase_price": float(purchase.purchase_price),
        })

    return jsonify(purchases_data)


@inventory_bp.route("/inventory/adjustments", methods=["GET", "POST"])
def inventory_adjustments():
    """Handle inventory adjustments - add new or list existing."""
    from models import db, SKU, Brand, Adjustment, PurchaseBatch, Stock
    
    if request.method == "POST":
        date_str = request.form.get("date")
        sku_id = request.form.get("sku_id")
        batch_id = request.form.get("batch_id")
        quantity_adjusted_str = request.form.get("quantity_adjusted")
        reason = request.form.get("reason")
        notes = request.form.get("notes")

        if not all([date_str, sku_id, batch_id, quantity_adjusted_str, reason]):
            return jsonify({"error": "Date, SKU, Batch, quantity, and reason are required"}), 400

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
                return jsonify({
                    "error": f"Adjustment quantity ({quantity_to_adjust}) exceeds stock in batch ({batch.remaining_quantity}) for {sku.brand.name} {sku.size}"
                }), 400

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

            batch.remaining_quantity -= quantity_to_adjust

            stock = Stock.query.filter_by(sku_id=sku_id).first()
            if stock:
                stock.quantity_in_stock -= quantity_to_adjust

            db.session.commit()
            return jsonify({
                "success": True,
                "message": f"Adjustment of {quantity_to_adjust} units for {sku.brand.name} {sku.size} recorded successfully.",
            })

        except ValueError:
            db.session.rollback()
            return jsonify({"error": "Invalid date or number format"}), 400
        except Exception as e:
            db.session.rollback()
            error_logger.error(f"Error adding adjustment: {str(e)}", exc_info=True)
            return jsonify({"error": "Error adding adjustment"}), 500

    # GET: Return list of adjustments
    adjustments_data = []
    adjustments = (
        Adjustment.query.join(SKU).join(Brand).order_by(Adjustment.date.desc()).all()
    )

    for adjustment in adjustments:
        adjustments_data.append({
            "date": adjustment.date.strftime("%Y-%m-%d"),
            "brand": adjustment.sku.brand.name,
            "sku": adjustment.sku.size,
            "quantity_adjusted": adjustment.quantity_adjusted,
            "reason": adjustment.reason,
            "notes": adjustment.notes or "",
        })

    return jsonify(adjustments_data)


@inventory_bp.route("/inventory/reports")
def inventory_reports():
    """Get inventory reports (low stock and expiry alerts)."""
    from models import db, SKU, Stock, Price
    from services import get_or_create_setting
    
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
            low_stock_items.append({
                "brand": sku.brand.name,
                "sku": sku.size,
                "stock": stock.quantity_in_stock,
                "price": float(current_price.price) if current_price else 0,
            })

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
            expiry_alerts.append({
                "brand": sku.brand.name,
                "sku": sku.size,
                "expiry_date": stock.expiry_date.strftime("%Y-%m-%d"),
                "days_left": days_until_expiry,
                "stock": stock.quantity_in_stock,
            })
    expiry_alerts.sort(key=lambda x: x["days_left"])

    return jsonify({
        "low_stock_items": low_stock_items,
        "expiry_alerts": expiry_alerts,
    })


@inventory_bp.route("/inventory/summary")
def inventory_summary():
    """Get paginated inventory summary with stats."""
    from models import db, SKU, Brand, Purchase, PurchaseBatch, Price, Adjustment, Setting
    
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    brand_id = request.args.get("brand_id")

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
    sku_ids_on_page = {b.purchase.sku_id for b in batches_page.items}

    # Fetch price history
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

    # Get adjustments by batch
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

        selling_price = 0
        sku_prices = price_history.get(sku.id, [])

        effective_price_entry = None
        for price_entry in reversed(sku_prices):
            if price_entry.effective_date <= purchase.date:
                effective_price_entry = price_entry
                break

        if not effective_price_entry and sku_prices:
            effective_price_entry = sku_prices[0]

        if effective_price_entry:
            selling_price = effective_price_entry.price

        remaining_quantity = batch.remaining_quantity
        total_adjustments = adjustments_by_batch.get(batch.id, 0)

        inventory_data.append({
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
        })

    # Summary stats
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

    setting = Setting.query.first()
    low_stock_threshold = setting.low_stock_threshold if setting else 10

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

    return jsonify({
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
    })
