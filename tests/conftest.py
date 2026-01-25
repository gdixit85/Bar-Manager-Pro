"""
Pytest fixtures for Bar Manager Pro tests.
"""
import pytest
import os
import sys
import tempfile

# Add the parent directory to the path so we can import app and models
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db
from models import Setting, Brand, SKU, Stock, Price


@pytest.fixture(scope='function')
def test_app():
    """Create a test Flask application with a temporary database."""
    # Create a temporary file for the test database
    db_fd, db_path = tempfile.mkstemp(suffix='.db')
    
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['WTF_CSRF_ENABLED'] = False
    app.config['SECRET_KEY'] = 'test-secret-key'
    
    with app.app_context():
        db.create_all()
        # Create default setting with PIN
        setting = Setting(
            vat_rate=0.10,
            low_stock_threshold=10,
            login_pin='1234'
        )
        db.session.add(setting)
        db.session.commit()
        
        yield app
        
        # Cleanup
        db.session.remove()
        db.drop_all()
    
    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture(scope='function')
def client(test_app):
    """Create a test client for the Flask application."""
    return test_app.test_client()


@pytest.fixture(scope='function')
def sample_brand(test_app):
    """Create a sample brand with SKU for testing."""
    with test_app.app_context():
        brand = Brand(name='Test Brand')
        db.session.add(brand)
        db.session.flush()
        
        sku = SKU(brand_id=brand.id, size='750ml')
        db.session.add(sku)
        db.session.flush()
        
        price = Price(sku_id=sku.id, price=500.0)
        db.session.add(price)
        
        stock = Stock(sku_id=sku.id, quantity_in_stock=100)
        db.session.add(stock)
        
        db.session.commit()
        
        return {'brand_id': brand.id, 'sku_id': sku.id, 'brand_name': brand.name}
