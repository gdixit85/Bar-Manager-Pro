import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import BarManagementDashboard, { apiService } from '../../BarManagementDashboard';

// Spy on the actual apiService methods
jest.spyOn(apiService, 'get');
jest.spyOn(apiService, 'post');

describe('BarManagementDashboard', () => {
  beforeEach(() => {
    // Clear mock history before each test
    apiService.get.mockClear();
    apiService.post.mockClear();
  });

  it('renders login form when not authenticated', () => {
    apiService.get.mockRejectedValue(new Error('Not authenticated'));

    render(<BarManagementDashboard />);

    expect(screen.getByText('Login')).toBeInTheDocument();
    expect(screen.getByLabelText('Username')).toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toBeInTheDocument();
  });

  it('renders dashboard when authenticated', async () => {
    const mockDashboardData = {
      today_revenue: 1000,
      brands: [{ id: 1, name: 'Test Brand' }],
    };

    apiService.get.mockResolvedValue(mockDashboardData);

    render(<BarManagementDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Bar Manager PRO')).toBeInTheDocument();
      expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    });
  });

  it('handles login successfully', async () => {
    apiService.get.mockRejectedValueOnce(new Error('Not authenticated'));
    apiService.post.mockResolvedValue({ success: true });
    apiService.get.mockResolvedValueOnce({
      today_revenue: 1000,
      brands: [{ id: 1, name: 'Test Brand' }],
    });

    render(<BarManagementDashboard />);

    const usernameInput = screen.getByLabelText('Username');
    const passwordInput = screen.getByLabelText('Password');
    const loginButton = screen.getByText('Login');

    fireEvent.change(usernameInput, { target: { value: 'admin' } });
    fireEvent.change(passwordInput, { target: { value: 'password' } });
    fireEvent.click(loginButton);

    await waitFor(() => {
      expect(apiService.post).toHaveBeenCalledWith('/login', expect.any(URLSearchParams), 'application/x-www-form-urlencoded');
      expect(screen.getByText('Bar Manager PRO')).toBeInTheDocument();
    });
  });

  it('handles login failure', async () => {
    apiService.get.mockRejectedValue(new Error('Not authenticated'));
    apiService.post.mockRejectedValue(new Error('Invalid credentials'));

    render(<BarManagementDashboard />);

    const usernameInput = screen.getByLabelText('Username');
    const passwordInput = screen.getByLabelText('Password');
    const loginButton = screen.getByText('Login');

    fireEvent.change(usernameInput, { target: { value: 'wrong' } });
    fireEvent.change(passwordInput, { target: { value: 'wrong' } });
    fireEvent.click(loginButton);

    await waitFor(() => {
      expect(screen.getByText('Invalid credentials')).toBeInTheDocument();
    });
  });

  it('navigates between views', async () => {
    const mockDashboardData = {
      today_revenue: 1000,
      brands: [{ id: 1, name: 'Test Brand' }],
    };

    apiService.get.mockResolvedValue(mockDashboardData);

    render(<BarManagementDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    });

    // Click on Sales Entry
    const salesButton = screen.getByText('Sales Entry');
    fireEvent.click(salesButton);

    expect(screen.getByText('Daily Sales Entry')).toBeInTheDocument();
  });

  it('handles logout', async () => {
    const mockDashboardData = {
      today_revenue: 1000,
      brands: [{ id: 1, name: 'Test Brand' }],
    };

    apiService.get.mockResolvedValue(mockDashboardData);
    apiService.post.mockResolvedValue({ success: true });

    render(<BarManagementDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Bar Manager PRO')).toBeInTheDocument();
    });

    const logoutButton = screen.getByText('Logout');
    fireEvent.click(logoutButton);

    await waitFor(() => {
      expect(apiService.post).toHaveBeenCalledWith('/logout');
      expect(screen.getByText('Login')).toBeInTheDocument();
    });
  });
});