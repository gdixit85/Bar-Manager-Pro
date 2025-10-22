import React from 'react';
import Select from 'react-select';
import { customSelectStyles } from './customSelectStyles';
import { X } from 'lucide-react';
import { showToast } from '../apiService';

export const SalesEntryRow = ({ entry, index, brands, skus, onUpdate, onRemove, onFetchSkus }) => {
    const brandOptions = Array.isArray(brands) ? brands.map(b => ({ value: b.id, label: b.name })) : [];
    const skuOptions = (skus[entry.brand_id] || []).map(s => ({ value: s.id, label: s.size }));

    const handleBrandChange = (selectedOption) => {
        const brandId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, brand_id: brandId, sku_id: '', quantity: '' });
        if (brandId) onFetchSkus(brandId);
    };

    const handleSkuChange = (selectedOption) => {
        const skuId = selectedOption ? selectedOption.value : '';
        onUpdate(index, { ...entry, sku_id: skuId });
    };

    // Find current inventory for selected brand + SKU combo
    // For existing sales being edited, show current inventory (which may be 0)
    // For new sales, show current inventory
    const currentInventory = entry.brand_id && entry.sku_id ?
        (skus[entry.brand_id] || []).find(s => s.id === entry.sku_id)?.current_inventory || 0 : 0;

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
                <label className="block text-sm font-semibold text-gray-300 mb-2">Current Inventory</label>
                <input type="text" className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" value={currentInventory} readOnly />
            </div>
            <div className="flex-1">
                <label className="block text-sm font-semibold text-gray-300 mb-2">Quantity</label>
                <input
                    type="number"
                    min="1"
                    className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                    value={entry.quantity}
                    onChange={(e) => {
                        const newQuantity = e.target.value;
                        // For existing sales being edited, allow any quantity (including reductions when inventory is 0)
                        // For new sales, check inventory
                        if (!entry.sale_id && parseInt(newQuantity, 10) > currentInventory) {
                            showToast(`Quantity cannot exceed available inventory of ${currentInventory}`, 'error');
                        } else {
                            onUpdate(index, { ...entry, quantity: newQuantity });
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