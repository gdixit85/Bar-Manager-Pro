import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { apiService, showToast } from '../apiService';
import { SalesEntryRow } from '../components/SalesEntryRow';
import { Plus } from 'lucide-react';

export const EditDayView = ({ brands, onDayUpdate }) => {
    const [selectedDate, setSelectedDate] = useState(new Date().toISOString().split('T')[0]);
    const [dayData, setDayData] = useState(null);
    const [salesEntries, setSalesEntries] = useState([]);
    const [skus, setSkus] = useState({});
    const [loading, setLoading] = useState(false);
    const [saving, setSaving] = useState(false);
    const [vatRate, setVatRate] = useState(0.1); // Default VAT rate

    useEffect(() => {
        const fetchSettings = async () => {
            try {
                const settings = await apiService.get('/settings');
                setVatRate(settings.vat_rate / 100);
            } catch (error) {
                showToast('Failed to load settings', 'error');
            }
        };
        fetchSettings();
    }, []);

    const { totalItems, totalRevenue, totalVat } = useMemo(() => {
        let items = 0;
        let revenue = 0;

        salesEntries.forEach(entry => {
            const quantity = parseInt(entry.quantity, 10);
            if (quantity > 0 && entry.sku_id) {
                // Use the actual sale revenue if it exists (for existing sales)
                // Otherwise calculate using the selected batch price (for new sales)
                if (entry.sale_id && entry.revenue) {
                    items += quantity;
                    revenue += parseFloat(entry.revenue);
                } else if (entry.batch_info && entry.batch_info.selling_price) {
                    // For new sales, use the selected batch price
                    items += quantity;
                    revenue += quantity * entry.batch_info.selling_price;
                } else if (entry.selling_price) {
                    // For existing sales without batch_info, use the historical price
                    items += quantity;
                    revenue += quantity * entry.selling_price;
                }
            }
        });

        const vat = revenue * vatRate;
        return { totalItems: items, totalRevenue: revenue, totalVat: vat };
    }, [salesEntries, vatRate]);

    const loadDayData = async () => {
        setLoading(true);
        try {
            const data = await apiService.get(`/edit_day/${selectedDate}`);
            setDayData(data);
            setSalesEntries(data.sales || []);
        } catch (error) {
            showToast('Failed to load day data', 'error');
            setDayData(null);
            setSalesEntries([]);
        } finally {
            setLoading(false);
        }
    };

    const fetchSkusForBrand = useCallback(async (brandId) => {
        if (!skus[brandId]) {
            try {
                const fetchedSkus = await apiService.get(`/get_skus/${brandId}`);
                setSkus(prev => ({ ...prev, [brandId]: fetchedSkus }));
            } catch (error) { /* Handled by apiService */ }
        }
    }, [skus]);

    useEffect(() => {
        if (salesEntries.length > 0) {
            salesEntries.forEach(entry => {
                if (entry.brand_id) {
                    fetchSkusForBrand(entry.brand_id);
                }
            });
        }
    }, [salesEntries, fetchSkusForBrand]);

    const handleUpdateEntry = (index, updatedEntry) => {
        setSalesEntries(salesEntries.map((e, i) => i === index ? updatedEntry : e));
    };

    const handleAddRow = () => setSalesEntries([...salesEntries, { brand_id: '', sku_id: '', quantity: '', isNew: true }]);
    const handleRemoveRow = async (index) => {
        const entryToRemove = salesEntries[index];

        if (!entryToRemove.sale_id) {
            if (salesEntries.length > 1) {
                setSalesEntries(salesEntries.filter((_, i) => i !== index));
            } else {
                showToast("At least one entry row is required.", "info");
            }
            return;
        }

        if (window.confirm('Are you sure you want to delete this sale record?')) {
            try {
                await apiService.post(`/delete_sale/${entryToRemove.sale_id}`);
                showToast('Sale deleted successfully', 'success');
                setSalesEntries(salesEntries.filter((_, i) => i !== index));
                if (onDayUpdate) onDayUpdate();
            } catch (error) {
                showToast('Failed to delete sale', 'error');
            }
        }
    };

    const saveDayData = async () => {
        setSaving(true);
        try {
            const updates = salesEntries
                .filter(e => e.sale_id && e.quantity)
                .map(e => ({
                    sale_id: e.sale_id,
                    quantity: parseInt(e.quantity, 10)
                }));

            const newSales = salesEntries
                .filter(e => e.isNew && e.brand_id && e.sku_id && e.quantity)
                .map(e => ({
                    brand_id: parseInt(e.brand_id, 10),
                    sku_id: parseInt(e.sku_id, 10),
                    quantity: parseInt(e.quantity, 10)
                }));

            if (updates.length > 0 || newSales.length > 0) {
                await apiService.post('/update_day_sales', { date: selectedDate, updates, newSales });
                showToast('Day data updated successfully', 'success');
                if (onDayUpdate) onDayUpdate();
                // Reload day data to get updated sales with IDs
                await loadDayData();
            } else {
                showToast('No changes to save.', 'info');
            }
        } catch (error) {
            showToast('Failed to save day data', 'error');
        } finally {
            setSaving(false);
        }
    };

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Edit Day</h2>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6 mb-6">
                <div className="flex gap-4 items-end mb-6">
                    <div>
                        <label htmlFor="edit-day-date" className="block text-sm font-semibold text-gray-300 mb-2">Select Date</label>
                        <input
                            id="edit-day-date"
                            type="date"
                            className="bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white w-48"
                            value={selectedDate}
                            onChange={(e) => setSelectedDate(e.target.value)}
                        />
                    </div>
                    <button
                        onClick={loadDayData}
                        disabled={loading}
                        className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50"
                    >
                        {loading ? 'Loading...' : 'Load Day'}
                    </button>
                </div>

                {dayData && (
                    <>
                        <div className="mb-6">
                            <h3 className="text-xl font-semibold mb-4">Sales Entries for {selectedDate}</h3>
                            {salesEntries.map((entry, index) => (
                                <SalesEntryRow key={index} {...{ entry, index, brands, skus, onUpdate: handleUpdateEntry, onRemove: handleRemoveRow, onFetchSkus: fetchSkusForBrand }} />
                            ))}
                            <div className="flex gap-4 mt-6">
                                <button onClick={handleAddRow} className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20"><Plus className="w-5 h-5 inline mr-2" />Add Row</button>
                                <button onClick={saveDayData} disabled={saving} className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50">{saving ? 'Saving...' : 'Save Changes'}</button>
                            </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                            <div className="bg-white/5 p-4 rounded-lg">
                                <h4 className="font-semibold text-gray-300">Total Revenue</h4>
                                <p className="text-2xl font-bold text-green-400">₹{totalRevenue.toFixed(2)}</p>
                            </div>
                            <div className="bg-white/5 p-4 rounded-lg">
                                <h4 className="font-semibold text-gray-300">Total Items Sold</h4>
                                <p className="text-2xl font-bold text-blue-400">{totalItems}</p>
                            </div>
                            <div className="bg-white/5 p-4 rounded-lg">
                                <h4 className="font-semibold text-gray-300">VAT Collected</h4>
                                <p className="text-2xl font-bold text-yellow-400">₹{totalVat.toFixed(2)}</p>
                            </div>
                        </div>
                    </>
                )}
            </div>
        </div>
    );
};

export default EditDayView;