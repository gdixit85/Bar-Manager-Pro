"""
Reports Routes Blueprint

Handles report generation, monthly reports, and report exports.
"""

from flask import Blueprint, request, jsonify
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
import os
import logging

reports_bp = Blueprint('reports', __name__)
error_logger = logging.getLogger('error')


@reports_bp.route("/reports/<report_type>", methods=["GET"])
def get_reports(report_type):
    """Get reports data for a specific report type and date range."""
    from models import db, SKU, Brand, Sale, Purchase, Adjustment, Stock, Price
    
    try:
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        if not start_date or not end_date:
            return jsonify({"error": "Start date and end date are required"}), 400

        from datetime import datetime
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
            page = int(request.args.get("page", 1))
            per_page = int(request.args.get("per_page", 50))

            skus_query = SKU.query.join(Brand).order_by(Brand.name, SKU.size)
            skus_page = skus_query.paginate(page=page, per_page=per_page, error_out=False)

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
                purchase_price = latest_purchase.purchase_price if latest_purchase else 0
                purchase_value = current_stock * purchase_price

                total_adjustments = (
                    db.session.query(db.func.sum(Adjustment.quantity_adjusted))
                    .filter_by(sku_id=sku.id)
                    .scalar() or 0
                )

                inventory_data.append({
                    "brand_name": sku.brand.name,
                    "sku_size": sku.size,
                    "current_stock": current_stock,
                    "unit_price": float(unit_price),
                    "value": float(value),
                    "purchase_price": float(purchase_price),
                    "purchase_value": float(purchase_value),
                    "last_updated": (
                        stock_entry.last_updated.strftime("%Y-%m-%d") if stock_entry else None
                    ),
                    "adjustments": total_adjustments,
                })

            return jsonify(inventory_data)

        elif report_type == "purchases":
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
        error_logger.error(f"Error generating {report_type} report: {str(e)}", exc_info=True)
        return jsonify({"error": "Failed to generate report"}), 500


@reports_bp.route("/reports", methods=["GET", "POST"])
def reports():
    """Get dashboard reports or generate monthly Excel report."""
    from models import db, SKU, Brand, Sale
    
    if request.method == "POST" or (
        request.method == "GET" and request.args.get("month")
    ):
        month_str = request.form.get("month") or request.args.get("month")
        if not month_str:
            return jsonify({"error": "Please select a month"}), 400

        try:
            year, month = map(int, month_str.split("-"))
            filename = f"{month:02d}-{year}-revenue-report.xlsx"

            desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
            reports_dir = os.path.join(desktop_path, "Reports")
            if not os.path.exists(reports_dir):
                os.makedirs(reports_dir)

            save_path = os.path.join(reports_dir, filename)
            _generate_monthly_report(year, month, save_path)

            return jsonify({
                "success": True,
                "message": f"Report saved to your Desktop as {filename}",
            })
        except ValueError:
            return jsonify({"error": "Invalid month format"}), 400
        except Exception as e:
            error_logger.error(f"Error generating monthly report: {str(e)}", exc_info=True)
            return jsonify({"error": "Error generating report"}), 500

    # GET request - return dashboard report data
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    today = date.today()

    revenue_trend = []
    for months_back in range(11, -1, -1):
        month_start = today.replace(day=1) - relativedelta(months=months_back)
        month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)

        monthly_revenue = (
            db.session.query(db.func.sum(Sale.revenue))
            .filter(Sale.date >= month_start, Sale.date <= month_end)
            .scalar() or 0
        )
        revenue_trend.append({
            "month": month_start.strftime("%b %Y"),
            "revenue": float(monthly_revenue)
        })

    month_start = today.replace(day=1)

    top_brands_query = (
        db.session.query(Brand.name, db.func.sum(Sale.revenue).label("total_revenue"))
        .select_from(Sale)
        .join(SKU, SKU.id == Sale.sku_id)
        .join(Brand, Brand.id == SKU.brand_id)
        .filter(Sale.date >= month_start, Sale.date <= today)
        .group_by(Brand.name)
        .order_by(db.func.sum(Sale.revenue).desc())
        .limit(10)
    )
    top_brands = top_brands_query.all()
    top_brands_data = [
        {"brand": brand, "revenue": float(revenue)} for brand, revenue in top_brands
    ]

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

    sales_page = detailed_sales_query.paginate(page=page, per_page=per_page, error_out=False)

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

    return jsonify({
        "revenue_trend": revenue_trend,
        "top_brands_data": top_brands_data,
        "detailed_sales": detailed_sales,
        "pagination": {
            "page": sales_page.page,
            "pages": sales_page.pages,
            "total": sales_page.total,
            "per_page": per_page,
            "has_next": sales_page.has_next,
            "has_prev": sales_page.has_prev,
        } if detailed_sales else None,
    })


def _generate_monthly_report(year, month, save_path):
    """Generate a multi-sheet Excel report and save it to save_path."""
    import pandas as pd
    from models import db, SKU, Brand, Sale
    
    month_start = date(year, month, 1)
    next_month = month_start.replace(day=28) + timedelta(days=4)
    month_end = next_month - timedelta(days=next_month.day)

    monthly_summary = (
        db.session.query(
            db.func.sum(Sale.revenue).label("total_revenue"),
            db.func.sum(Sale.vat_amount).label("total_vat"),
        )
        .filter(Sale.date.between(month_start, month_end))
        .first()
    )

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

    daily_sales_results = daily_sales_query.all()
    df_daily_sales = pd.DataFrame(daily_sales_results)

    with pd.ExcelWriter(save_path, engine="openpyxl") as writer:
        summary_data = {
            "Metric": ["Total Revenue", "Total VAT"],
            "Amount": [
                float(monthly_summary.total_revenue or 0),
                float(monthly_summary.total_vat or 0),
            ],
        }
        df_summary = pd.DataFrame(summary_data)
        df_summary.to_excel(writer, sheet_name="Monthly Summary", index=False)

        if not df_daily_sales.empty:
            df_daily_sales["date"] = pd.to_datetime(df_daily_sales["date"])
            grouped_sales = df_daily_sales.groupby(df_daily_sales["date"].dt.date)

            for sale_date, sales_for_day in grouped_sales:
                sheet_name = sale_date.strftime("%Y-%m-%d")
                sales_for_day = sales_for_day.drop(columns=["date"]).reset_index(drop=True)

                total_daily_revenue = sales_for_day["revenue"].sum()
                total_daily_vat = sales_for_day["vat_amount"].sum()

                totals_row = pd.DataFrame({
                    "brand": [""],
                    "sku": [""],
                    "quantity": [""],
                    "revenue": [total_daily_revenue],
                    "vat_amount": [total_daily_vat],
                })

                empty_row = pd.DataFrame([["", "", "", "", ""]], columns=sales_for_day.columns)
                sales_for_day = pd.concat([sales_for_day, empty_row, totals_row], ignore_index=True)
                sales_for_day.to_excel(writer, sheet_name=sheet_name, index=False)


@reports_bp.route("/export-report", methods=["POST"])
def export_report():
    """Export report data to CSV on Desktop."""
    import pandas as pd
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

        return jsonify({
            "success": True,
            "message": f"Report saved to Desktop/Reports/{filename}"
        })
    except Exception as e:
        error_logger.error(f"Error exporting report: {str(e)}", exc_info=True)
        return jsonify({"error": "Could not save report."}), 500
