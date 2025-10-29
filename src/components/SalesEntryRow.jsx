import React, { useState, useEffect } from 'react';
import Select from 'react-select';
import { customSelectStyles } from './customSelectStyles';
import { X } from 'lucide-react';
import { apiService, showToast } from '../apiService';

export const SalesEntryRow = ({ entry, index, brands, skus, onUpdate, onRemove, onFetchSkus }) => {
    const [availableBatches, setAvailableBatches] = useState([]);
    const [loadingBatches, setLoadingBatches] = useState(false);

    const brandOptions = Array.isArray(brands) ? brands.map(b => ({ value: b.id, label: b.name })) : [];
    const skuOptions = (skus[entry.brand_id] || []).map(s => ({ value: s.id, label: s.size }));

    const handleBrandChange = (selectedOption) => {
        const brandId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, brand_id: brandId, sku_id: '', batch_info: null, quantity: '' });
        setAvailableBatches([]);
        if (brandId) onFetchSkus(brandId);
    };

    const handleSkuChange = (selectedOption) => {
        const skuId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, sku_id: skuId, batch_info: null, quantity: '' });
        if (entry.brand_id && skuId) {
            fetchAvailableBatches(entry.brand_id, skuId);
        } else {
            setAvailableBatches([]);
        }
    };

    const fetchAvailableBatches = async (brandId, skuId) => {
        setLoadingBatches(true);
        try {
            const batches = await apiService.get(`/get_available_batches/${brandId}/${skuId}`);
            setAvailableBatches(batches || []);
        } catch (error) {
            setAvailableBatches([]);
            showToast('Failed to load available batches', 'error');
        } finally {
            setLoadingBatches(false);
        }
    };

    const handleBatchChange = (selectedOption) => {
        const batchInfo = selectedOption ? selectedOption.value : null;
        onUpdate(index, { ...entry, batch_info: batchInfo, quantity: '' });
    };

    // When the component loads or the SKU changes, fetch the batches
    useEffect(() => {
        if (entry.brand_id && entry.sku_id) {
            fetchAvailableBatches(entry.brand_id, entry.sku_id);
        }
    }, [entry.brand_id, entry.sku_id]); // Rerun when brand or SKU changes

    // When batches are loaded, if a batch is already selected in the draft, ensure it's set
    useEffect(() => {
        if (availableBatches.length > 0 && entry.batch_info) {
            // Find the full batch object from the loaded batches
            const matchingBatch = availableBatches.find(
                b => b.purchase_date === entry.batch_info.purchase_date &&
                     b.selling_price === entry.batch_info.selling_price
            );
            if (matchingBatch) {
                // Update the entry with the full batch info, including the correct remaining_quantity
                onUpdate(index, { ...entry, batch_info: matchingBatch });
            }
        }
    }, [availableBatches]); // Rerun only when batches are loaded

    const batchOptions = availableBatches.map(batch => ({
        value: batch,
        label: batch.display_text
    }));

    const selectedBatchOption = entry.batch_info ?
        batchOptions.find(option => option.value.selling_price === entry.batch_info.selling_price &&
                                   option.value.purchase_date === entry.batch_info.purchase_date) : null;

    const maxQuantity = entry.batch_info ? entry.batch_info.remaining_quantity : 0;

    return (
        <div className={`flex gap-4 items-end mb-4 ${entry.isNew ? 'bg-green-500/10' : ''}`}>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Brand</label>
                <Select styles={customSelectStyles} options={brandOptions} value={brandOptions.find(b => b.value === entry.brand_id)} onChange={handleBrandChange} isClearable />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">SKU</label>
                <Select styles={customSelectStyles} options={skuOptions} value={skuOptions.find(s => s.value === entry.sku_id)} onChange={handleSkuChange} isDisabled={!entry.brand_id} isClearable />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Price Variant {loadingBatches ? '(Loading...)' : ''}</label>
                <Select
                    styles={customSelectStyles}
                    options={batchOptions}
                    value={selectedBatchOption}
                    onChange={handleBatchChange}
                    isDisabled={!entry.sku_id || loadingBatches}
                    placeholder={loadingBatches ? "Loading batches..." : "Select price variant"}
                    isClearable
                />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Available Qty</label>
                <input type="text" className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" value={maxQuantity} readOnly />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Quantity</label>
                <input
                    type="number"
                    min="1"
                    max={maxQuantity}
                    className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                    value={entry.quantity}
                    onChange={(e) => {
                        const newQuantity = parseInt(e.target.value, 10);
                        if (newQuantity > maxQuantity) {
                            showToast(`Quantity cannot exceed available inventory of ${maxQuantity}`, 'error');
                        } else {
                            onUpdate(index, { ...entry, quantity: e.target.value });
                        }
                    }}
                />
            </div>
            <button onClick={() => onRemove(index)} aria-label="Remove sale" className="bg-red-500 text-white px-4 py-2 rounded-lg hover:bg-red-600 h-11">
                <X className="w-5 h-5 mx-auto" />
            </button>
        </div>
    );
};