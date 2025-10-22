import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom';
import { EditDayView } from '../EditDayView';
import { apiService } from '../../apiService';

// Spy on the actual apiService methods
jest.spyOn(apiService, 'get');
jest.spyOn(apiService, 'post');

// Mock the window.confirm method
global.confirm = () => true;

describe('EditDayView', () => {
  const brands = [
    { id: 1, name: 'Test Brand 1' },
    { id: 2, name: 'Test Brand 2' },
  ];

  beforeEach(() => {
    // Clear mock history before each test
    apiService.get.mockClear();
    apiService.post.mockClear();
  });

  it('loads and displays sales data for a selected date', async () => {
    const salesData = {
      sales: [
        { sale_id: 1, brand_id: 1, sku_id: 1, quantity: 5 },
        { sale_id: 2, brand_id: 2, sku_id: 2, quantity: 10 },
      ],
    };
    const skusData1 = [{ id: 1, size: '750ml', price: 100, current_inventory: 20 }];
    const skusData2 = [{ id: 2, size: '375ml', price: 50, current_inventory: 30 }];

    apiService.get
      .mockResolvedValueOnce({ vat_rate: 10 }) // Initial settings fetch
      .mockResolvedValueOnce(salesData) // loadDayData fetch
      .mockResolvedValueOnce(skusData1) // fetchSkusForBrand for brand 1
      .mockResolvedValueOnce(skusData2); // fetchSkusForBrand for brand 2

    render(<EditDayView brands={brands} />);

    fireEvent.change(screen.getByLabelText('Select Date'), { target: { value: '2025-10-19' } });
    fireEvent.click(screen.getByText('Load Day'));

    // Wait for the UI to update with the fetched data
    expect(await screen.findByDisplayValue('5')).toBeInTheDocument();
    expect(await screen.findByDisplayValue('10')).toBeInTheDocument();

    // Verify API calls
    expect(apiService.get).toHaveBeenCalledWith('/settings');
    expect(apiService.get).toHaveBeenCalledWith('/edit_day/2025-10-19');
    expect(apiService.get).toHaveBeenCalledWith('/get_skus/1');
    expect(apiService.get).toHaveBeenCalledWith('/get_skus/2');
  });

  it('updates sales data when a quantity is changed and saved', async () => {
    const salesData = {
      sales: [{ sale_id: 1, brand_id: 1, sku_id: 1, quantity: 5 }],
    };
    const skusData = [{ id: 1, size: '750ml', price: 100, current_inventory: 20 }];

    apiService.get
      .mockResolvedValueOnce({ vat_rate: 10 })
      .mockResolvedValueOnce(salesData)
      .mockResolvedValue(skusData);
    apiService.post.mockResolvedValue({ success: true });

    render(<EditDayView brands={brands} />);

    fireEvent.change(screen.getByLabelText('Select Date'), { target: { value: '2025-10-19' } });
    fireEvent.click(screen.getByText('Load Day'));

    const quantityInput = await screen.findByDisplayValue('5');
    await userEvent.clear(quantityInput);
    await userEvent.type(quantityInput, '7');

    fireEvent.click(screen.getByText('Save Changes'));

    await waitFor(() => {
      expect(apiService.post).toHaveBeenCalledWith('/update_day_sales', {
        date: '2025-10-19',
        updates: [{ sale_id: 1, quantity: 7 }],
        newSales: [],
      });
    });
  });

  it('deletes a sale when the remove button is clicked', async () => {
    const salesData = {
      sales: [{ sale_id: 1, brand_id: 1, sku_id: 1, quantity: 5 }],
    };
    const skusData = [{ id: 1, size: '750ml', price: 100, current_inventory: 20 }];

    apiService.get
      .mockResolvedValueOnce({ vat_rate: 10 })
      .mockResolvedValueOnce(salesData)
      .mockResolvedValue(skusData);
    apiService.post.mockResolvedValue({ success: true });

    render(<EditDayView brands={brands} />);

    fireEvent.change(screen.getByLabelText('Select Date'), { target: { value: '2025-10-19' } });
    fireEvent.click(screen.getByText('Load Day'));

    // Wait for the row to render and find the delete button by its aria-label
    const deleteButton = await screen.findByLabelText('Remove sale');
    await userEvent.click(deleteButton);

    await waitFor(() => {
      expect(apiService.post).toHaveBeenCalledWith('/delete_sale/1');
    });
  });
});