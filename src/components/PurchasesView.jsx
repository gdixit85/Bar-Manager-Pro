import React, { useState, useCallback } from 'react';
import Select from 'react-select';
import { apiService, showToast } from '../apiService';
import { customSelectStyles } from '../components/customSelectStyles';
import { Plus, X } from 'lucide-react';

const PurchaseEntryRow = ({ entry, index, brands, skus, onUpdate, onRemove, onFetchSkus }) => {
    const brandOptions = Array.isArray(brands) ? brands.map(b => ({ value: b.id, label: b.name })) : [];
    const skuOptions = (skus[entry.brand_id] || []).map(s => ({ value: s.id, label: s.size }));

    const handleBrandChange = (selectedOption) => {
        const brandId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, brand_id: brandId, sku_id: '', quantity: '', purchase_price: '', selling_price: '' });
        if (brandId) onFetchSkus(brandId);
    };

    const handleSkuChange = (selectedOption) => {
        const skuId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, sku_id: skuId });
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
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Quantity</label>
                <input type="number" min="1" className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" value={entry.quantity} onChange={(e) => onUpdate(index, { ...entry, quantity: e.target.value })} />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Cost Price</label>
                <input type="number" min="0" step="0.01" className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" value={entry.purchase_price} onChange={(e) => onUpdate(index, { ...entry, purchase_price: e.target.value })} />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Selling Price</label>
                <input type="number" min="0" step="0.01" className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" value={entry.selling_price} onChange={(e) => onUpdate(index, { ...entry, selling_price: e.target.value })} required />
            </div>
            <button onClick={() => onRemove(index)} className="bg-red-500 text-white px-4 py-2 rounded-lg hover:bg-red-600 h-11">
                <X className="w-5 h-5 mx-auto" />
            </button>
        </div>
    );
};

const PurchasesView = ({ brands, onPurchaseSuccess }) => {
    const [purchaseDate, setPurchaseDate] = useState(new Date().toISOString().split('T')[0]);
    const [purchaseEntries, setPurchaseEntries] = useState([{ brand_id: '', sku_id: '', quantity: '', purchase_price: '', selling_price: '' }]);
    const [skus, setSkus] = useState({});
    const [isLoading, setIsLoading] = useState(false);

    const fetchSkusForBrand = useCallback(async (brandId) => {
        if (!skus[brandId]) {
            try {
                const fetchedSkus = await apiService.get(`/get_skus/${brandId}`);
                setSkus(prev => ({ ...prev, [brandId]: fetchedSkus }));
            } catch (error) { /* Handled by apiService */ }
        }
    }, [skus]);

    const handleUpdateEntry = (index, updatedEntry) => {
        setPurchaseEntries(purchaseEntries.map((e, i) => i === index ? updatedEntry : e));
    };

    const handleAddRow = () => setPurchaseEntries([...purchaseEntries, { brand_id: '', sku_id: '', quantity: '', purchase_price: '', selling_price: '' }]);
    const handleRemoveRow = (index) => {
        if (purchaseEntries.length > 1) setPurchaseEntries(purchaseEntries.filter((_, i) => i !== index));
        else showToast("At least one entry row is required.", "info");
    };

    const handleSubmit = async () => {
        if (!purchaseDate) return showToast("Please select a purchase date.", "error");
        const validEntries = purchaseEntries.filter(e => e.brand_id && e.sku_id && e.quantity && e.purchase_price && e.selling_price && parseInt(e.quantity, 10) > 0 && parseFloat(e.purchase_price) > 0 && parseFloat(e.selling_price) >= 0);
        if (validEntries.length < purchaseEntries.length || validEntries.length === 0) {
            return showToast("Please fill all fields or remove incomplete rows.", "error");
        }

        const promises = validEntries.map(entry => {
            const payload = new URLSearchParams();
            payload.append('date', purchaseDate);
            payload.append('sku_id', entry.sku_id);
            payload.append('quantity', entry.quantity);
            payload.append('purchase_price', entry.purchase_price);
            if (entry.selling_price) {
                payload.append('selling_price', entry.selling_price);
            }
            return apiService.post('/inventory/purchases', payload, 'application/x-www-form-urlencoded');
        });

        setIsLoading(true);
        try {
            const results = await Promise.all(promises);
            const success = results.every(r => r.success);
            if (success) {
                showToast('All purchases recorded successfully!', 'success');
                setPurchaseEntries([{ brand_id: '', sku_id: '', quantity: '', purchase_price: '', selling_price: '' }]);
                if (onPurchaseSuccess) {
                    onPurchaseSuccess();
                }
            } else {
                showToast('Some purchases failed to record.', 'error');
            }
        } catch (error) {
            // This will be handled by the apiService's generic error handler
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Record Purchases</h2>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6 mb-6">
                <div className="mb-4">
                    <label className="block text-sm font-semibold text-gray-300 mb-2">Purchase Date</label>
                    <input type="date" className="bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white w-48" value={purchaseDate} onChange={(e) => setPurchaseDate(e.target.value)} />
                </div>
                {purchaseEntries.map((entry, index) => (
                    <PurchaseEntryRow key={index} {...{ entry, index, brands, skus, onUpdate: handleUpdateEntry, onRemove: handleRemoveRow, onFetchSkus: fetchSkusForBrand }} />
                ))}
                <div className="flex gap-4 mt-6">
                    <button onClick={handleAddRow} className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20"><Plus className="w-5 h-5 inline mr-2" />Add Row</button>
                    <button onClick={handleSubmit} disabled={isLoading} className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50">{isLoading ? 'Recording...' : 'Record Purchase'}</button>
                </div>
            </div>
        </div>
    );
};

export default PurchasesView;