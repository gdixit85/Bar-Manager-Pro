import React from 'react';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { DashboardView } from '../../BarManagementDashboard';

describe('DashboardView', () => {
  const mockData = {
    today_revenue: 1500,
    previous_day_revenue: 1200,
    monthly_revenue: 45000,
    monthly_tax: 4500,
    low_stock_alerts: [{ id: 1, name: 'Low Stock Item' }],
    expiry_alerts: [{ id: 2, name: 'Expiring Item' }],
    revenue_trend: [
      { month: 'Jan', revenue: 40000 },
      { month: 'Feb', revenue: 45000 },
    ],
  };

  it('renders dashboard metrics correctly', () => {
    render(<DashboardView data={mockData} />);

    expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    expect(screen.getByText('₹1,500')).toBeInTheDocument(); // Today's Revenue
    expect(screen.getByText('₹1,200')).toBeInTheDocument(); // Previous Day Revenue
    expect(screen.getByText('₹45,000')).toBeInTheDocument(); // Monthly Revenue
    expect(screen.getByText('₹4,500')).toBeInTheDocument(); // Monthly Tax
    expect(screen.getByText('1')).toBeInTheDocument(); // Low Stock Alerts
    expect(screen.getByText('1')).toBeInTheDocument(); // Expiry Alerts
  });

  it('renders revenue trend chart', () => {
    render(<DashboardView data={mockData} />);

    expect(screen.getByText('Revenue Trend (Last 12 Months)')).toBeInTheDocument();
  });

  it('handles null data gracefully', () => {
    render(<DashboardView data={null} />);

    expect(screen.getByText('Dashboard Overview')).toBeInTheDocument();
    expect(screen.getByText('₹0')).toBeInTheDocument();
  });
});