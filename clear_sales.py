from app import app, db
from models import Sale, Stock
from datetime import datetime


def clear_sales_for_date(target_date_str):
    """
    Clears all sales for a specific date and restores the inventory
    to its state before those sales were made.
    """
    try:
        target_date = datetime.strptime(target_date_str, "%Y-%m-%d").date()
    except ValueError:
        print(
            f"Error: Invalid date format for '{target_date_str}'. Please use YYYY-MM-DD."
        )
        return

    with app.app_context():
        # Find all sales for the target date
        sales_to_delete = Sale.query.filter_by(date=target_date).all()

        if not sales_to_delete:
            print(f"No sales found for {target_date_str}.")
            return

        print(
            f"Found {len(sales_to_delete)} sales records for {target_date_str}. Reverting stock levels..."
        )

        for sale in sales_to_delete:
            # Find the corresponding stock record
            stock = Stock.query.filter_by(sku_id=sale.sku_id).first()
            if stock:
                print(
                    f"  - Restoring {sale.quantity} units for SKU ID {sale.sku_id}. Old stock: {stock.quantity_in_stock}, New stock: {stock.quantity_in_stock + sale.quantity}"
                )
                stock.quantity_in_stock += sale.quantity
            else:
                print(
                    f"  - WARNING: No stock record found for SKU ID {sale.sku_id}. Cannot restore quantity."
                )

            # Delete the sale record
            db.session.delete(sale)

        try:
            db.session.commit()
            print("\nSuccessfully deleted sales records and restored stock levels.")
        except Exception as e:
            db.session.rollback()
            print(f"\nAn error occurred. Rolling back changes. Error: {e}")


if __name__ == "__main__":
    # The date provided by the user
    date_to_clear = "2025-10-19"
    clear_sales_for_date(date_to_clear)
