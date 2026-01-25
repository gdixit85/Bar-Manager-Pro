import React, { useState, useEffect, useCallback } from 'react';
import { apiService, showToast } from '../apiService';
import { MetricCard } from '../components/MetricCard';
import { Package, DollarSign, AlertTriangle, Search } from 'lucide-react';
import Select from 'react-select';
import { customSelectStyles } from './customSelectStyles';

const InventorySummaryView = () => {
    const [inventoryData, setInventoryData] = useState([]);
    const [summaryStats, setSummaryStats] = useState({
        total_items: 0,
        total_value: 0,
        low_stock_count: 0,
    });
    const [lowStockThreshold, setLowStockThreshold] = useState(10);
    const [loading, setLoading] = useState(true);
    const [page, setPage] = useState(1);
    const [totalPages, setTotalPages] = useState(1);
    const [brands, setBrands] = useState([]);
    const [selectedBrand, setSelectedBrand] = useState(null);
    const [highlightedRow, setHighlightedRow] = useState(null);
    const [sortBy, setSortBy] = useState('brand_name');
    const [sortDirection, setSortDirection] = useState('asc');
    const [perPage, setPerPage] = useState(20);
    const [showLowStockOnly, setShowLowStockOnly] = useState(false);


    const fetchInventorySummary = useCallback(async (pageNum, brandId) => {
        setLoading(true);
        try {
            let url = `/inventory/summary?page=${pageNum}`;
            if (brandId) {
                url += `&brand_id=${brandId}`;
            }
            const data = await apiService.get(url);
            setInventoryData(data.inventory_data);
            setSummaryStats({
                total_items: data.total_items,
                total_value: data.total_value,
                low_stock_count: data.low_stock_count,
            });
            if (typeof data.low_stock_threshold === 'number') {
                setLowStockThreshold(data.low_stock_threshold);
            }
            setTotalPages(data.pagination.pages);
        } catch (error) {
            showToast('Failed to load inventory summary', 'error');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        const fetchBrands = async () => {
            try {
                const brandsData = await apiService.get('/brands');
                setBrands(brandsData.map(b => ({ value: b.id, label: b.name })));
            } catch (error) {
                showToast('Failed to load brands', 'error');
            }
        };
        fetchBrands();
    }, []);

    useEffect(() => {
        fetchInventorySummary(page, selectedBrand?.value);
    }, [page, selectedBrand, fetchInventorySummary]);

    // Listen for settings updates and refetch data
    useEffect(() => {
        const handleSettingsUpdate = (event) => {
            // Update the local threshold immediately
            if (event.detail && typeof event.detail.low_stock_threshold === 'number') {
                setLowStockThreshold(event.detail.low_stock_threshold);
            }
            // Refetch inventory data to get updated low stock count
            fetchInventorySummary(page, selectedBrand?.value);
        };
        
        window.addEventListener('settingsUpdated', handleSettingsUpdate);
        return () => {
            window.removeEventListener('settingsUpdated', handleSettingsUpdate);
        };
    }, [page, selectedBrand, fetchInventorySummary]);

    const handleBrandChange = (option) => {
        setPage(1);
        setSelectedBrand(option);
    };

    const handleRowClick = (index) => {
        setHighlightedRow(index);
    };

    if (loading && inventoryData.length === 0) {
        return <div className="text-center py-8">Loading inventory summary...</div>;
    }

    return (
        <div>
            <h2 className="text-3xl font-bold mb-6">Inventory Summary</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                <MetricCard title="Total Inventory" value={summaryStats.total_items} icon={Package} color="text-blue-400" />
                <MetricCard title="Total Purchase Value" value={`₹${summaryStats.total_value.toLocaleString()}`} icon={DollarSign} color="text-yellow-400" />
                <MetricCard title="Low Stock Items" value={summaryStats.low_stock_count} icon={AlertTriangle} color="text-red-400" />
            </div>
            <div className="w-72 mb-6">
                <Select
                    styles={customSelectStyles}
                    options={brands}
                    value={selectedBrand}
                    onChange={handleBrandChange}
                    isClearable
                    placeholder={
                        <div className="flex items-center">
                            <Search className="w-4 h-4 mr-2 text-gray-400" />
                            <span>Search by brand...</span>
                        </div>
                    }
                />
            </div>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6">
                <div className="overflow-x-auto">
                    <table className="w-full text-left">
                        <thead className="bg-white/10">
                            <tr className="border-b border-white/20">
                                <th className="py-3 px-4 text-gray-300 font-semibold">Brand</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">SKU</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Purchase Date</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Current Inventory</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Selling Price</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Purchase Price</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Adjustments</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Last Updated</th>
                            </tr>
                        </thead>
                        <tbody>
                            {inventoryData.map((item, index) => (
                                <tr
                                    key={index}
                                    onClick={() => handleRowClick(index)}
                                    className={`border-b border-white/10 cursor-pointer ${highlightedRow === index ? 'bg-white/20' : ''} ${item.current_stock < lowStockThreshold ? 'text-red-400' : ''}`}
                                >
                                    <td className="py-3 px-4">{item.brand_name}</td>
                                    <td className="py-3 px-4">{item.sku_size}</td>
                                    <td className="py-3 px-4">{item.purchase_date}</td>
                                    <td className="py-3 px-4">{item.current_stock}</td>
                                    <td className="py-3 px-4">₹{item.unit_price}</td>
                                    <td className="py-3 px-4">₹{item.purchase_price}</td>
                                    <td className="py-3 px-4">{item.adjustments}</td>
                                    <td className="py-3 px-4">{item.last_updated}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
                {totalPages > 1 && (
                    <div className="flex justify-center items-center mt-6">
                        <button
                            onClick={() => setPage(page > 1 ? page - 1 : 1)}
                            disabled={page === 1}
                            className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20 disabled:opacity-50"
                        >
                            Previous
                        </button>
                        <span className="mx-4">Page {page} of {totalPages}</span>
                        <button
                            onClick={() => setPage(page < totalPages ? page + 1 : totalPages)}
                            disabled={page === totalPages}
                            className="bg-white/10 text-white border border-white/20 px-4 py-2 rounded-lg hover:bg-white/20 disabled:opacity-50"
                        >
                            Next
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
};

export default InventorySummaryView;