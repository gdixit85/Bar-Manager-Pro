import sys
import os
import pytest

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app, db
from models import Brand, SKU, Sale, DraftSale, Stock, Price
from datetime import date


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.drop_all()


def test_login(client):
    """Test login with correct and incorrect credentials."""
    # Test successful login
    response = client.post(
        "/login", data={"username": "admin", "password": "12345"}, follow_redirects=True
    )
    assert response.status_code == 200

    # Test unsuccessful login
    response = client.post(
        "/login",
        data={"username": "admin", "password": "wrongpassword"},
        follow_redirects=True,
    )
    assert b"Invalid credentials" in response.data


def test_create_brand_and_sku(client):
    """Test creating a new brand and SKU."""
    with client.session_transaction() as sess:
        sess["logged_in"] = True

    response = client.post(
        "/settings/brands",
        data={"brand_name": "Test Brand", "sku_size": "750ml", "initial_price": "100"},
    )
    assert response.status_code == 200
    assert response.json["success"] is True
    assert (
        'Brand "Test Brand" and SKU "750ml" added successfully'
        in response.json["message"]
    )


def test_save_draft_sale(client):
    """Test saving a draft sale."""
    with client.session_transaction() as sess:
        sess["logged_in"] = True

    # Create a brand, SKU, price, and stock
    brand = Brand(name="Test Brand")
    db.session.add(brand)
    db.session.commit()
    sku = SKU(brand_id=brand.id, size="750ml")
    db.session.add(sku)
    db.session.commit()
    price = Price(sku_id=sku.id, price=100)
    db.session.add(price)
    stock = Stock(sku_id=sku.id, quantity_in_stock=10)
    db.session.add(stock)
    db.session.commit()

    response = client.post(
        "/data_entry",
        data={
            "sale_date": "2025-10-19",
            "brand_id": brand.id,
            "sku_id": sku.id,
            "quantity": "5",
            "finalize": "0",
        },
    )
    assert response.status_code == 200
    assert b"Draft saved" in response.data

    # Verify that the draft sale was created
    draft_sale = DraftSale.query.first()
    assert draft_sale is not None
    assert draft_sale.quantity == 5

    # Verify that the stock was not affected
    stock = Stock.query.first()
    assert stock.quantity_in_stock == 10


def test_finalize_sale(client):
    """Test finalizing a sale."""
    with client.session_transaction() as sess:
        sess["logged_in"] = True

    # Create a brand, SKU, price, and stock
    brand = Brand(name="Test Brand")
    db.session.add(brand)
    db.session.commit()
    sku = SKU(brand_id=brand.id, size="750ml")
    db.session.add(sku)
    db.session.commit()
    price = Price(sku_id=sku.id, price=100)
    db.session.add(price)
    stock = Stock(sku_id=sku.id, quantity_in_stock=10)
    db.session.add(stock)
    db.session.commit()

    # Create a draft sale
    draft_sale = DraftSale(date=date(2025, 10, 19), sku_id=sku.id, quantity=5)
    db.session.add(draft_sale)
    db.session.commit()

    response = client.post(
        "/data_entry",
        data={
            "sale_date": "2025-10-19",
            "brand_id": brand.id,
            "sku_id": sku.id,
            "quantity": "5",
            "finalize": "1",
        },
    )
    assert response.status_code == 200
    assert b"Day finalized" in response.data

    # Verify that the sale was created
    sale = Sale.query.first()
    assert sale is not None
    assert sale.quantity == 5

    # Verify that the draft sale was deleted
    draft_sale = DraftSale.query.first()
    assert draft_sale is None

    # Verify that the stock was updated
    stock = Stock.query.first()
    assert stock.quantity_in_stock == 5
