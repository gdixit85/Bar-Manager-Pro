"""
Tests for PIN-based authentication.
"""
import pytest


class TestPinLogin:
    """Tests for PIN login functionality."""
    
    def test_login_with_correct_pin(self, client):
        """Test that login succeeds with correct PIN."""
        response = client.post('/login', data={'pin': '1234'})
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert 'dashboardData' in data
    
    def test_login_with_incorrect_pin(self, client):
        """Test that login fails with incorrect PIN."""
        response = client.post('/login', data={'pin': '0000'})
        assert response.status_code == 401
        data = response.get_json()
        assert 'error' in data
        assert 'Invalid PIN' in data['error']
    
    def test_login_with_empty_pin(self, client):
        """Test that login fails with empty PIN."""
        response = client.post('/login', data={'pin': ''})
        assert response.status_code == 401
        data = response.get_json()
        assert 'error' in data
    
    def test_login_with_missing_pin(self, client):
        """Test that login fails when PIN is not provided."""
        response = client.post('/login', data={})
        assert response.status_code == 401
        data = response.get_json()
        assert 'error' in data


class TestLogout:
    """Tests for logout functionality."""
    
    def test_logout(self, client):
        """Test that logout works correctly."""
        # First login
        client.post('/login', data={'pin': '1234'})
        
        # Then logout
        response = client.post('/logout')
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
