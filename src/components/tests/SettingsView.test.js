import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { SettingsView, apiService } from '../../BarManagementDashboard';

// Spy on the actual apiService methods
jest.spyOn(apiService, 'get');
jest.spyOn(apiService, 'post');

describe('SettingsView', () => {
  beforeEach(() => {
    // Clear mock history before each test
    apiService.get.mockClear();
    apiService.post.mockClear();
  });

  it('renders settings form correctly', () => {
    render(<SettingsView />);

    expect(screen.getByText('General Settings')).toBeInTheDocument();
    expect(screen.getByLabelText('VAT Rate (%)')).toBeInTheDocument();
    expect(screen.getByLabelText('Low Stock Threshold')).toBeInTheDocument();
    expect(screen.getByText('Save Settings')).toBeInTheDocument();
  });

  it('loads settings on mount', async () => {
    const mockSettings = {
      vat_rate: 12,
      low_stock_threshold: 15,
    };

    apiService.get.mockResolvedValue(mockSettings);

    render(<SettingsView />);

    await waitFor(() => {
      expect(apiService.get).toHaveBeenCalledWith('/settings');
    });

    expect(screen.getByDisplayValue('12')).toBeInTheDocument();
    expect(screen.getByDisplayValue('15')).toBeInTheDocument();
  });

  it('updates settings values', () => {
    render(<SettingsView />);

    const vatInput = screen.getByLabelText('VAT Rate (%)');
    const thresholdInput = screen.getByLabelText('Low Stock Threshold');

    fireEvent.change(vatInput, { target: { value: '15' } });
    fireEvent.change(thresholdInput, { target: { value: '20' } });

    expect(vatInput.value).toBe('15');
    expect(thresholdInput.value).toBe('20');
  });

  it('saves settings successfully', async () => {
    apiService.get.mockResolvedValue({ vat_rate: 10, low_stock_threshold: 10 });
    apiService.post.mockResolvedValue({ success: true });

    render(<SettingsView />);

    const saveButton = screen.getByText('Save Settings');
    fireEvent.click(saveButton);

    await waitFor(() => {
      expect(apiService.post).toHaveBeenCalledWith('/settings', expect.any(URLSearchParams), 'application/x-www-form-urlencoded');
    });
  });

  it('shows loading state while saving', async () => {
    apiService.get.mockResolvedValue({ vat_rate: 10, low_stock_threshold: 10 });
    apiService.post.mockImplementation(() => new Promise(resolve => setTimeout(() => resolve({ success: true }), 100)));

    render(<SettingsView />);

    const saveButton = screen.getByText('Save Settings');
    fireEvent.click(saveButton);

    expect(screen.getByText('Saving...')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Save Settings')).toBeInTheDocument();
    });
  });
});