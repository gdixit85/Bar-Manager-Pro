"""
Tests for dashboard API endpoints.
"""
import pytest


class TestDashboard:
    """Tests for dashboard data endpoint."""
    
    def test_get_dashboard_data(self, client):
        """Test that dashboard endpoint returns expected data structure."""
        response = client.get('/dashboard')
        assert response.status_code == 200
        data = response.get_json()
        
        # Check required fields exist
        assert 'today_revenue' in data
        assert 'previous_day_revenue' in data
        assert 'monthly_revenue' in data
        assert 'monthly_tax' in data
        assert 'low_stock_alerts' in data
        assert 'expiry_alerts' in data
        assert 'revenue_trend' in data
        assert 'brands' in data
    
    def test_dashboard_revenue_values_are_numeric(self, client):
        """Test that revenue values are numeric."""
        response = client.get('/dashboard')
        data = response.get_json()
        
        assert isinstance(data['today_revenue'], (int, float))
        assert isinstance(data['previous_day_revenue'], (int, float))
        assert isinstance(data['monthly_revenue'], (int, float))
        assert isinstance(data['monthly_tax'], (int, float))
    
    def test_dashboard_revenue_trend_structure(self, client):
        """Test that revenue trend has expected structure."""
        response = client.get('/dashboard')
        data = response.get_json()
        
        assert isinstance(data['revenue_trend'], list)
        # Should have 12 months of data
        assert len(data['revenue_trend']) == 12
        
        # Each month should have month and revenue keys
        for month_data in data['revenue_trend']:
            assert 'month' in month_data
            assert 'revenue' in month_data


class TestConfig:
    """Tests for config endpoint."""
    
    def test_get_config(self, client):
        """Test that config endpoint returns expected data."""
        response = client.get('/api/config')
        assert response.status_code == 200
        data = response.get_json()
        
        # Config should have barName and dashboardTitle
        assert 'barName' in data
        assert 'dashboardTitle' in data
