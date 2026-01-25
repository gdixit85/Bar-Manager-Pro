from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date

db = SQLAlchemy()


class Brand(db.Model):
    __tablename__ = "brands"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String, unique=True, nullable=False, index=True)
    skus = db.relationship("SKU", backref="brand", lazy=True)


class SKU(db.Model):
    __tablename__ = "skus"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    brand_id = db.Column(
        db.Integer, db.ForeignKey("brands.id"), nullable=False, index=True
    )
    size = db.Column(db.String, nullable=False, index=True)
    prices = db.relationship("Price", backref="sku", lazy=True)
    stocks = db.relationship("Stock", backref="sku", lazy=True)
    purchases = db.relationship("Purchase", backref="sku", lazy=True)
    adjustments = db.relationship("Adjustment", backref="sku", lazy=True)
    sales = db.relationship("Sale", backref="sku", lazy=True)
    draft_sales = db.relationship("DraftSale", backref="sku", lazy=True)


class Price(db.Model):
    __tablename__ = "prices"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    sku_id = db.Column(db.Integer, db.ForeignKey("skus.id"), nullable=False, index=True)
    price = db.Column(db.Float, nullable=False, default=0.0)
    effective_date = db.Column(db.Date, nullable=False, default=date.today, index=True)


class Stock(db.Model):
    __tablename__ = "stock"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    sku_id = db.Column(db.Integer, db.ForeignKey("skus.id"), nullable=False, index=True)
    quantity_in_stock = db.Column(db.Integer, nullable=False, default=0)
    expiry_date = db.Column(db.Date, nullable=True, index=True)
    last_updated = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Purchase(db.Model):
    __tablename__ = "purchases"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    date = db.Column(db.Date, nullable=False, index=True)
    sku_id = db.Column(db.Integer, db.ForeignKey("skus.id"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    purchase_price = db.Column(db.Float, nullable=False)


class Adjustment(db.Model):
    __tablename__ = "adjustments"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    date = db.Column(db.Date, nullable=False, index=True)
    sku_id = db.Column(db.Integer, db.ForeignKey("skus.id"), nullable=False, index=True)
    purchase_batch_id = db.Column(
        db.Integer, db.ForeignKey("purchase_batches.id"), nullable=True, index=True
    )
    quantity_adjusted = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String, nullable=False)
    notes = db.Column(db.String, nullable=True)


class Sale(db.Model):
    __tablename__ = "sales"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    date = db.Column(db.Date, nullable=False, index=True)
    sku_id = db.Column(db.Integer, db.ForeignKey("skus.id"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    batch_ids_json = db.Column(db.String, nullable=True)  # Store selected batch IDs as JSON
    revenue = db.Column(db.Float, nullable=False)
    vat_amount = db.Column(db.Float, nullable=False)


class DraftSale(db.Model):
    __tablename__ = "draft_sales"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    date = db.Column(db.Date, nullable=False, index=True)
    sku_id = db.Column(db.Integer, db.ForeignKey("skus.id"), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    batch_ids_json = db.Column(db.String, nullable=True)


class PurchaseBatch(db.Model):
    __tablename__ = "purchase_batches"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    purchase_id = db.Column(
        db.Integer, db.ForeignKey("purchases.id"), nullable=False, index=True
    )
    remaining_quantity = db.Column(db.Integer, nullable=False, default=0)
    allocated_quantity = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    purchase = db.relationship("Purchase", backref="batches")


class Setting(db.Model):
    __tablename__ = "settings"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    vat_rate = db.Column(db.Float, nullable=False, default=0.10)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    low_stock_threshold = db.Column(db.Integer, nullable=False, default=10)
    login_pin = db.Column(db.String(10), nullable=False, default="1234")
