import React, { useState, useCallback } from 'react';
import Select from 'react-select';
import { apiService, showToast } from '../apiService';
import { customSelectStyles } from '../components/customSelectStyles';
import { Plus, X } from 'lucide-react';

const AdjustmentEntryRow = ({ entry, index, brands, skus, batches, onUpdate, onRemove, onFetchSkus, onFetchBatches }) => {
    const brandOptions = Array.isArray(brands) ? brands.map(b => ({ value: b.id, label: b.name })) : [];
    const skuOptions = (skus[entry.brand_id] || []).map(s => ({ value: s.id, label: s.size }));
    const batchOptions = (batches[entry.sku_id] || []).map(b => ({ value: b.batch_ids[0], label: b.display_text }));
    const reasonOptions = [
        { value: 'breakage', label: 'Breakage' },
        { value: 'theft', label: 'Theft' },
        { value: 'other', label: 'Other' },
    ];

    const handleBrandChange = (selectedOption) => {
        const brandId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, brand_id: brandId, sku_id: '', batch_id: '', quantity: '', reason: '' });
        if (brandId) onFetchSkus(brandId);
    };

    const handleSkuChange = (selectedOption) => {
        const skuId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, sku_id: skuId, batch_id: '' });
        if (skuId) onFetchBatches(entry.brand_id, skuId);
    };

    const handleBatchChange = (selectedOption) => {
        const batchId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, batch_id: batchId });
    };

    const handleReasonChange = (selectedOption) => {
        const reason = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, reason: reason });
    };

    return (
        <div className="flex gap-4 items-end mb-4">
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Brand</label>
                <Select styles={customSelectStyles} options={brandOptions} value={brandOptions.find(b => b.value === entry.brand_id)} onChange={handleBrandChange} isClearable />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">SKU</label>
                <Select styles={customSelectStyles} options={skuOptions} value={skuOptions.find(s => s.value === entry.sku_id)} onChange={handleSkuChange} isDisabled={!entry.brand_id} isClearable />
            </div>
            <div className="flex-[2]">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Batch</label>
                <Select styles={customSelectStyles} options={batchOptions} value={batchOptions.find(b => b.value === entry.batch_id)} onChange={handleBatchChange} isDisabled={!entry.sku_id} isClearable />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Quantity</label>
                <input type="number" min="1" className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" value={entry.quantity} onChange={(e) => onUpdate(index, { ...entry, quantity: e.target.value })} />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Reason</label>
                <Select styles={customSelectStyles} options={reasonOptions} value={reasonOptions.find(r => r.value === entry.reason)} onChange={handleReasonChange} isClearable />
            </div>
            <button onClick={() => onRemove(index)} className="bg-red-500 text-white px-4 py-2 rounded-lg hover:bg-red-600 h-11">
                <X className="w-5 h-5 mx-auto" />
            </button>
        </div>
    );
};

const AdjustmentsView = ({ brands, onAdjustmentSuccess }) => {
    const [adjustmentDate, setAdjustmentDate] = useState(new Date().toISOString().split('T')[0]);
    const [adjustmentEntries, setAdjustmentEntries] = useState([{ brand_id: '', sku_id: '', batch_id: '', quantity: '', reason: '' }]);
    const [skus, setSkus] = useState({});
    const [batches, setBatches] = useState({});
    const [isLoading, setIsLoading] = useState(false);

    const fetchSkusForBrand = useCallback(async (brandId) => {
        if (!skus[brandId]) {
            try {
                const fetchedSkus = await apiService.get(`/get_skus/${brandId}`);
                setSkus(prev => ({ ...prev, [brandId]: fetchedSkus }));
            } catch (error) { /* Handled by apiService */ }
        }
    }, [skus]);

    const fetchBatchesForSku = useCallback(async (brandId, skuId) => {
        if (!batches[skuId]) {
            try {
                const fetchedBatches = await apiService.get(`/get_available_batches/${brandId}/${skuId}`);
                setBatches(prev => ({ ...prev, [skuId]: fetchedBatches }));
            } catch (error) { /* Handled by apiService */ }
        }
    }, [batches]);

    const handleUpdateEntry = (index, updatedEntry) => {
        setAdjustmentEntries(adjustmentEntries.map((e, i) => i === index ? updatedEntry : e));
    };

    const handleAddRow = () => setAdjustmentEntries([...adjustmentEntries, { brand_id: '', sku_id: '', batch_id: '', quantity: '', reason: '' }]);
    const handleRemoveRow = (index) => {
        if (adjustmentEntries.length > 1) setAdjustmentEntries(adjustmentEntries.filter((_, i) => i !== index));
        else showToast("At least one entry row is required.", "info");
    };

    const handleSubmit = async () => {
        if (!adjustmentDate) return showToast("Please select an adjustment date.", "error");
        const validEntries = adjustmentEntries.filter(e => e.brand_id && e.sku_id && e.batch_id && e.quantity && e.reason && parseInt(e.quantity, 10) > 0);
        if (validEntries.length < adjustmentEntries.length || validEntries.length === 0) {
            return showToast("Please fill all fields or remove incomplete rows.", "error");
        }

        const promises = validEntries.map(entry => {
            const payload = new URLSearchParams();
            payload.append('date', adjustmentDate);
            payload.append('sku_id', entry.sku_id);
            payload.append('batch_id', entry.batch_id);
            payload.append('quantity_adjusted', entry.quantity);
            payload.append('reason', entry.reason);
            return apiService.post('/inventory/adjustments', payload, 'application/x-www-form-urlencoded');
        });

        setIsLoading(true);
        try {
            const results = await Promise.all(promises);
            const success = results.every(r => r.success);
            if (success) {
                showToast('All adjustments recorded successfully!', 'success');
                setAdjustmentEntries([{ brand_id: '', sku_id: '', batch_id: '', quantity: '', reason: '' }]);
                if (onAdjustmentSuccess) {
                    onAdjustmentSuccess();
                }
            } else {
                showToast('Some adjustments failed to record.', 'error');
            }
        } catch (error) {
            // This will be handled by the apiService's generic error handler
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Inventory Adjustments</h2>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6 mb-6">
                <div className="mb-4">
                    <label className="block text-sm font-semibold text-gray-300 mb-2">Adjustment Date</label>
                    <input type="date" className="bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white w-48" value={adjustmentDate} onChange={(e) => setAdjustmentDate(e.target.value)} />
                </div>
                {adjustmentEntries.map((entry, index) => (
                    <AdjustmentEntryRow key={index} {...{ entry, index, brands, skus, batches, onUpdate: handleUpdateEntry, onRemove: handleRemoveRow, onFetchSkus: fetchSkusForBrand, onFetchBatches: fetchBatchesForSku }} />
                ))}
                <div className="flex gap-4 mt-6">
                    <button onClick={handleAddRow} className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20"><Plus className="w-5 h-5 inline mr-2" />Add Row</button>
                    <button onClick={handleSubmit} disabled={isLoading} className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50">{isLoading ? 'Recording...' : 'Record Adjustment'}</button>
                </div>
            </div>
        </div>
    );
};

export default AdjustmentsView;