import React, { useState, useEffect, useCallback, useRef } from 'react';
import { apiService, showToast } from '../apiService';
import { SalesEntryRow } from './SalesEntryRow';
import { Plus } from 'lucide-react';

const SalesEntryView = ({ brands, onSaleSuccess }) => {
    const [saleDate, setSaleDate] = useState(new Date().toISOString().split('T')[0]);
    const [salesEntries, setSalesEntries] = useState([{ brand_id: '', sku_id: '', batch_info: null, quantity: '' }]);
    const [skus, setSkus] = useState({});
    const [isLoading, setIsLoading] = useState(false);

    // Use a ref to get the latest skus state in useCallback without adding it as a dependency
    const skusRef = useRef(skus);
    skusRef.current = skus;

    const fetchSkusForBrand = useCallback(async (brandId) => {
        if (!skusRef.current[brandId]) {
            try {
                const fetchedSkus = await apiService.get(`/get_skus/${brandId}`);
                setSkus(prev => ({ ...prev, [brandId]: fetchedSkus }));
            } catch (error) { /* Handled by apiService */ }
        }
    }, []); // Empty dependency array makes the function stable

    useEffect(() => {
        const fetchDraftSales = async () => {
            try {
                const data = await apiService.get(`/get_draft_sales/${saleDate}`);
                if (data && data.length > 0) {
                    const brandIds = [...new Set(data.map(item => item.brand_id))];
                    // Use Promise.all to fetch SKUs concurrently
                    await Promise.all(brandIds.map(id => fetchSkusForBrand(id)));
                    setSalesEntries(data);
                } else {
                    setSalesEntries([{ brand_id: '', sku_id: '', batch_info: null, quantity: '' }]);
                }
            } catch (error) {
                showToast('Failed to load draft sales.', 'error');
            }
        };

        if (saleDate) {
            fetchDraftSales();
        }
    }, [saleDate, fetchSkusForBrand]);

    const handleUpdateEntry = (index, updatedEntry) => {
        setSalesEntries(salesEntries.map((e, i) => i === index ? updatedEntry : e));
    };

    const handleAddRow = () => setSalesEntries([...salesEntries, { brand_id: '', sku_id: '', batch_info: null, quantity: '' }]);
    const handleRemoveRow = (index) => {
        if (salesEntries.length > 1) setSalesEntries(salesEntries.filter((_, i) => i !== index));
        else showToast("At least one entry row is required.", "info");
    };

    const handleSubmit = async (finalize) => {
        if (!saleDate) return showToast("Please select a sale date.", "error");
        const validEntries = salesEntries.filter(e => e.brand_id && e.sku_id && e.batch_info && e.quantity && parseInt(e.quantity, 10) > 0);
        if (validEntries.length < salesEntries.length || validEntries.length === 0) {
            return showToast("Please fill all fields or remove incomplete rows.", "error");
        }

        const payload = new URLSearchParams();
        payload.append('sale_date', saleDate);
        validEntries.forEach(e => {
            payload.append('batch_ids', JSON.stringify(e.batch_info.batch_ids));
            payload.append('selling_price', e.batch_info.selling_price);
            payload.append('quantity', parseInt(e.quantity, 10));
        });
        payload.append('finalize', finalize ? '1' : '0');

        setIsLoading(true);
        try {
            const result = await apiService.post('/data_entry', payload, 'application/x-www-form-urlencoded');
            showToast(result.message || 'Sales submitted successfully!', 'success');
            if (finalize) {
                setSalesEntries([{ brand_id: '', sku_id: '', batch_info: null, quantity: '' }]);
            }

            if (onSaleSuccess) {
                onSaleSuccess();
            }

        } catch (error) { /* Handled by apiService */ } finally {
            setIsLoading(false);
        }
    };

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Daily Sales Entry</h2>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6 mb-6">
                <div className="mb-4">
                    <label className="block text-sm font-semibold text-gray-300 mb-2">Sale Date</label>
                    <input type="date" className="bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white w-48" value={saleDate} max={new Date().toISOString().split('T')[0]} onChange={(e) => setSaleDate(e.target.value)} />
                </div>
                {salesEntries.map((entry, index) => (
                    <SalesEntryRow key={index} {...{ entry, index, brands, skus, onUpdate: handleUpdateEntry, onRemove: handleRemoveRow, onFetchSkus: fetchSkusForBrand }} />
                ))}
                <div className="flex gap-4 mt-6">
                    <button onClick={handleAddRow} className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20"><Plus className="w-5 h-5 inline mr-2" />Add Row</button>
                    <button onClick={() => handleSubmit(false)} disabled={isLoading} className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20 disabled:opacity-50">{isLoading ? 'Saving...' : 'Save Draft'}</button>
                    <button onClick={() => handleSubmit(true)} disabled={isLoading} className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50">{isLoading ? 'Finalizing...' : 'Finalize Day'}</button>
                </div>
            </div>
        </div>
    );
};

export default SalesEntryView;