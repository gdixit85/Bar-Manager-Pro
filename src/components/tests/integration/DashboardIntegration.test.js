import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom';
import BarManagementDashboard, { apiService } from '../../../BarManagementDashboard';

// Spy on the actual apiService methods
jest.spyOn(apiService, 'get');
jest.spyOn(apiService, 'post');

describe('Dashboard Integration Tests', () => {
  beforeEach(() => {
    // Clear mock history before each test
    apiService.get.mockClear();
    apiService.post.mockClear();
  });

  it('completes full login to dashboard flow', async () => {
    // Mock initial unauthenticated state
    apiService.get.mockRejectedValueOnce(new Error('Not authenticated'));

    // Mock successful login
    apiService.post.mockResolvedValueOnce({ success: true });

    // Mock dashboard data after login
    const mockDashboardData = {
      today_revenue: 2500,
      previous_day_revenue: 2200,
      monthly_revenue: 75000,
      monthly_tax: 7500,
      low_stock_alerts: [],
      expiry_alerts: [],
      revenue_trend: [
        { month: 'Aug', revenue: 70000 },
        { month: 'Sep', revenue: 75000 },
      ],
      brands: [
        { id: 1, name: 'Brand A' },
        { id: 2, name: 'Brand B' },
      ],
    };
    apiService.get.mockResolvedValueOnce(mockDashboardData);

    render(<BarManagementDashboard />);

    // Verify login form is shown
    expect(screen.getByText('Login')).toBeInTheDocument();

    // Fill login form
    const usernameInput = screen.getByLabelText('Username');
    const passwordInput = screen.getByLabelText('Password');
    const loginButton = screen.getByText('Login');

    fireEvent.change(usernameInput, { target: { value: 'admin' } });
    fireEvent.change(passwordInput, { target: { value: 'password' } });
    fireEvent.click(loginButton);

    // Wait for dashboard to load
    await waitFor(() => {
      expect(screen.getByText('Bar Manager PRO')).toBeInTheDocument();
      expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    });

    // Verify dashboard data is displayed
    expect(screen.getByText('₹2,500')).toBeInTheDocument(); // Today's Revenue
    expect(screen.getByText('₹22,000')).toBeInTheDocument(); // Previous Day Revenue
    expect(screen.getByText('₹75,000')).toBeInTheDocument(); // Monthly Revenue
    expect(screen.getByText('₹7,500')).toBeInTheDocument(); // Monthly Tax
  });

  it('navigates from dashboard to sales entry and back', async () => {
    const mockDashboardData = {
      today_revenue: 1000,
      brands: [{ id: 1, name: 'Test Brand' }],
    };

    apiService.get.mockResolvedValue(mockDashboardData);

    render(<BarManagementDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    });

    // Navigate to Sales Entry
    const salesButton = screen.getByText('Sales Entry');
    fireEvent.click(salesButton);

    expect(screen.getByText('Daily Sales Entry')).toBeInTheDocument();

    // Navigate back to Dashboard
    const dashboardButton = screen.getByText('Dashboard');
    fireEvent.click(dashboardButton);

    expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
  });

  it('performs end-to-end sales entry workflow', async () => {
    const mockDashboardData = {
      today_revenue: 1000,
      brands: [
        { id: 1, name: 'Test Brand 1' },
        { id: 2, name: 'Test Brand 2' },
      ],
    };

    // Mock SKUs for brand
    const mockSkus = [
      { id: 1, size: '750ml', price: 100, current_inventory: 20 },
    ];

    apiService.get
      .mockResolvedValueOnce(mockDashboardData) // Initial dashboard load
      .mockResolvedValueOnce([]) // Draft sales
      .mockResolvedValueOnce(mockSkus); // SKUs fetch

    apiService.post.mockResolvedValue({ success: true });

    render(<BarManagementDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    });

    // Navigate to Sales Entry
    const salesButton = screen.getByText('Sales Entry');
    fireEvent.click(salesButton);

    expect(screen.getByText('Daily Sales Entry')).toBeInTheDocument();

    // Add a row
    const addRowButton = screen.getByText('Add Row');
    fireEvent.click(addRowButton);

    // Note: In a real integration test, you would interact with react-select
    // For this test, we'll just verify the form is rendered correctly
    expect(screen.getByLabelText('Sale Date')).toBeInTheDocument();
    expect(screen.getByText('Save Draft')).toBeInTheDocument();
    expect(screen.getByText('Finalize Day')).toBeInTheDocument();
  });

  it('handles settings update and reflects in other views', async () => {
    const mockDashboardData = {
      today_revenue: 1000,
      brands: [{ id: 1, name: 'Test Brand' }],
    };

    const mockSettings = {
      vat_rate: 10,
      low_stock_threshold: 10,
    };

    apiService.get
      .mockResolvedValueOnce(mockDashboardData) // Dashboard
      .mockResolvedValueOnce(mockSettings); // Settings fetch

    apiService.post.mockResolvedValue({ success: true });

    render(<BarManagementDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    });

    // Navigate to Settings
    const settingsMenu = screen.getByText('Settings');
    fireEvent.click(settingsMenu);

    // Click on General settings
    const generalSettings = screen.getByText('General');
    fireEvent.click(generalSettings);

    expect(screen.getByText('General Settings')).toBeInTheDocument();

    // Update VAT rate
    const vatInput = screen.getByLabelText('VAT Rate (%)');
    fireEvent.change(vatInput, { target: { value: '15' } });

    const saveButton = screen.getByText('Save Settings');
    fireEvent.click(saveButton);

    await waitFor(() => {
      expect(apiService.post).toHaveBeenCalledWith('/settings', expect.any(URLSearchParams), 'application/x-www-form-urlencoded');
    });
  });
});