"""
Tests for inventory API endpoints.
"""
import pytest


class TestSettings:
    """Tests for settings endpoint."""
    
    def test_get_settings(self, client):
        """Test that settings endpoint returns expected data."""
        response = client.get('/settings')
        assert response.status_code == 200
        data = response.get_json()
        
        assert 'vat_rate' in data
        assert 'low_stock_threshold' in data
        assert 'login_pin' in data
    
    def test_update_settings(self, client):
        """Test that settings can be updated."""
        response = client.post('/settings', data={
            'vat_rate': '15',
            'low_stock_threshold': '20'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        
        # Verify the update
        response = client.get('/settings')
        data = response.get_json()
        assert data['vat_rate'] == 15.0
        assert data['low_stock_threshold'] == 20
    
    def test_update_pin(self, client):
        """Test that PIN can be updated via settings."""
        response = client.post('/settings', data={
            'vat_rate': '10',
            'low_stock_threshold': '10',
            'login_pin': '5678'
        })
        assert response.status_code == 200
        
        # Verify new PIN works
        response = client.post('/login', data={'pin': '5678'})
        assert response.status_code == 200
    
    def test_invalid_pin_rejected(self, client):
        """Test that invalid PIN formats are rejected."""
        response = client.post('/settings', data={
            'vat_rate': '10',
            'low_stock_threshold': '10',
            'login_pin': 'abc'  # Non-numeric
        })
        assert response.status_code == 400


class TestBrands:
    """Tests for brands endpoint."""
    
    def test_get_brands(self, client, sample_brand):
        """Test that brands endpoint returns list of brands."""
        response = client.get('/brands')
        assert response.status_code == 200
        data = response.get_json()
        
        assert isinstance(data, list)
        assert len(data) >= 1
        
        # Check structure
        brand = data[0]
        assert 'id' in brand
        assert 'name' in brand


class TestInventorySummary:
    """Tests for inventory summary endpoint."""
    
    def test_get_inventory_summary(self, client, sample_brand):
        """Test inventory summary returns expected structure."""
        response = client.get('/inventory/summary')
        assert response.status_code == 200
        data = response.get_json()
        
        assert 'inventory_data' in data
        assert 'total_value' in data
        assert 'low_stock_count' in data
        assert 'low_stock_threshold' in data
        assert 'pagination' in data
