import React, { useState, useEffect, useCallback } from 'react';
import CreatableSelect from 'react-select/creatable';
import { apiService, showToast } from '../apiService';
import { customSelectStyles } from '../components/customSelectStyles';
import { Plus, X } from 'lucide-react';

const BrandsView = ({ onBrandsUpdate }) => {
    const [brands, setBrands] = useState([]);
    const [loading, setLoading] = useState(true);
    const [selectedBrand, setSelectedBrand] = useState(null);
    const [isAddingBrand, setIsAddingBrand] = useState(false);
    const [newBrandName, setNewBrandName] = useState('');
    const [initialSkus, setInitialSkus] = useState([{ size: '', price: '' }]);
    const [newSku, setNewSku] = useState({ size: '', price: '' });

    const fetchBrands = useCallback(async () => {
        setLoading(true);
        try {
            const data = await apiService.get('/settings/brands');
            setBrands(data);
        } catch (error) {
            showToast('Failed to load brands', 'error');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchBrands();
    }, [fetchBrands]);

    const handleSelectBrand = (selected) => {
        setIsAddingBrand(false);
        if (selected) {
            const brand = brands.find(b => b.id === selected.value);
            setSelectedBrand(brand);
        } else {
            setSelectedBrand(null);
        }
    };

    const handleCreateBrand = (inputValue) => {
        setIsAddingBrand(true);
        setSelectedBrand(null);
        setNewBrandName(inputValue);
    };

    const handleAddInitialSku = () => {
        setInitialSkus([...initialSkus, { size: '', price: '' }]);
    };

    const handleInitialSkuChange = (index, field, value) => {
        const updatedSkus = [...initialSkus];
        updatedSkus[index][field] = value;
        setInitialSkus(updatedSkus);
    };

    const saveNewBrand = async () => {
        if (!newBrandName.trim()) return showToast('Brand name is required.', 'error');
        const validSkus = initialSkus.filter(sku => sku.size.trim() && sku.price.trim());
        if (validSkus.length === 0) return showToast('At least one valid SKU is required.', 'error');

        try {
            for (const sku of validSkus) {
                const payload = new URLSearchParams({
                    brand_name: newBrandName,
                    sku_size: sku.size,
                    initial_price: sku.price,
                });
                await apiService.post('/settings/brands', payload, 'application/x-www-form-urlencoded');
            }
            showToast('Brand and SKUs added successfully', 'success');
            setNewBrandName('');
            setInitialSkus([{ size: '', price: '' }]);
            setIsAddingBrand(false);
            fetchBrands();
            if (onBrandsUpdate) onBrandsUpdate();
        } catch (error) {
            showToast('Failed to save brand', 'error');
        }
    };

    const addSkuToBrand = async () => {
        if (!selectedBrand || !newSku.size.trim() || !newSku.price.trim()) {
            return showToast('All fields are required.', 'error');
        }
        try {
            const payload = new URLSearchParams({
                brand_name: selectedBrand.name,
                sku_size: newSku.size,
                initial_price: newSku.price,
            });
            await apiService.post('/settings/brands', payload, 'application/x-www-form-urlencoded');
            showToast('SKU added successfully', 'success');
            setNewSku({ size: '', price: '' });
            // Refetch brands and update the selected brand view
            const data = await apiService.get('/settings/brands');
            setBrands(data);
            const updatedBrand = data.find(b => b.id === selectedBrand.id);
            setSelectedBrand(updatedBrand);

        } catch (error) {
            showToast('Failed to add SKU', 'error');
        }
    };

    const deleteSku = async (skuId) => {
        if (window.confirm('Are you sure you want to delete this SKU?')) {
            try {
                await apiService.post(`/settings/sku/delete/${skuId}`);
                showToast('SKU deleted successfully', 'success');
                // Refetch brands and update the selected brand view
                const data = await apiService.get('/settings/brands');
                setBrands(data);
                if (selectedBrand) {
                    const updatedBrand = data.find(b => b.id === selectedBrand.id);
                    setSelectedBrand(updatedBrand || null);
                }
            } catch (error) {
                showToast('Failed to delete SKU', 'error');
            }
        }
    };

    const brandOptions = brands.map(brand => ({ value: brand.id, label: brand.name }));

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Brands & SKUs Management</h2>

            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6 mb-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-end">
                    <div>
                        <label className="block text-sm font-semibold text-gray-300 mb-2">Search or Select a Brand</label>
                        <CreatableSelect
                            styles={customSelectStyles}
                            options={brandOptions}
                            onChange={handleSelectBrand}
                            onCreateOption={handleCreateBrand}
                            value={selectedBrand ? brandOptions.find(b => b.value === selectedBrand.id) : null}
                            isClearable
                            placeholder="Type to search, select, or create a brand..."
                        />
                    </div>
                    <div className="flex gap-4">
                        <button onClick={() => { setIsAddingBrand(true); setSelectedBrand(null); }} className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold h-11 w-full">
                            <Plus className="w-5 h-5 inline mr-2" />Add New Brand
                        </button>
                        {selectedBrand && (
                            <button onClick={() => setSelectedBrand(null)} className="bg-gray-500 text-white px-4 py-2 rounded-lg hover:bg-gray-600 h-11 w-full">
                                Discard Selection
                            </button>
                        )}
                    </div>
                </div>
            </div>

            {selectedBrand && !isAddingBrand && (
                <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6">
                    <h3 className="text-2xl font-bold mb-4">{selectedBrand.name}</h3>
                    <div className="space-y-2 mb-6">
                        {selectedBrand.skus.map(sku => (
                            <div key={sku.id} className="flex justify-between items-center p-3 bg-white/5 rounded-lg">
                                <span>{sku.size}</span>
                                <span className="text-gray-400">₹{sku.price.toFixed(2)}</span>
                                <button onClick={() => deleteSku(sku.id)} className="text-red-400 hover:text-red-300"><X className="w-4 h-4" /></button>
                            </div>
                        ))}
                    </div>
                    <div className="border-t border-white/20 pt-6">
                        <h4 className="text-lg font-semibold mb-4">Add New SKU</h4>
                        <div className="flex gap-4 items-end">
                            <input type="text" placeholder="SKU Size" value={newSku.size} onChange={e => setNewSku({ ...newSku, size: e.target.value })} className="flex-grow bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" />
                            <input type="number" placeholder="Unit Price" value={newSku.price} onChange={e => setNewSku({ ...newSku, price: e.target.value })} className="flex-grow bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" />
                            <button onClick={addSkuToBrand} className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold h-11">Add SKU</button>
                        </div>
                    </div>
                </div>
            )}

            {isAddingBrand && (
                <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6">
                    <h3 className="text-2xl font-bold mb-4">Add New Brand</h3>
                    <input type="text" placeholder="Brand Name" value={newBrandName} onChange={e => setNewBrandName(e.target.value)} className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white mb-6" />
                    <h4 className="text-lg font-semibold mb-4">Initial SKUs</h4>
                    {initialSkus.map((sku, index) => (
                        <div key={index} className="flex gap-4 items-end mb-4">
                            <input type="text" placeholder="SKU Size" value={sku.size} onChange={e => handleInitialSkuChange(index, 'size', e.target.value)} className="flex-grow bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" />
                            <input type="number" placeholder="Unit Price" value={sku.price} onChange={e => handleInitialSkuChange(index, 'price', e.target.value)} className="flex-grow bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white" />
                        </div>
                    ))}
                    <button onClick={handleAddInitialSku} className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20 mb-6">
                        <Plus className="w-5 h-5 inline mr-2" />Add Another SKU
                    </button>
                    <div className="flex justify-end gap-4">
                        <button onClick={() => setIsAddingBrand(false)} className="bg-white/10 text-white px-4 py-2 rounded-lg hover:bg-white/20">Cancel</button>
                        <button onClick={saveNewBrand} className="bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold">Save Brand</button>
                    </div>
                </div>
            )}
        </div>
    );
};

export default BrandsView;