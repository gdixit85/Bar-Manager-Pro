import React, { useState, useEffect, useCallback } from 'react';
import { apiService, showToast } from '../apiService';
import { MetricCard } from '../components/MetricCard';
import { Package, DollarSign, AlertTriangle } from 'lucide-react';

const InventorySummaryView = () => {
    const [inventoryData, setInventoryData] = useState([]);
    const [loading, setLoading] = useState(true);
    const [page, setPage] = useState(1);
    const [totalPages, setTotalPages] = useState(1);

    const fetchInventorySummary = useCallback(async (pageNum) => {
        setLoading(true);
        try {
            const data = await apiService.get(`/inventory/summary?page=${pageNum}`);
            setInventoryData(data.inventory_data);
            setTotalPages(data.pagination.pages);
        } catch (error) {
            showToast('Failed to load inventory summary', 'error');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchInventorySummary(page);
    }, [page, fetchInventorySummary]);

    if (loading) {
        return <div className="text-center py-8">Loading inventory summary...</div>;
    }

    return (
        <div>
            <div className="flex justify-between items-center mb-6">
                <h2 className="text-3xl font-bold">Inventory Summary</h2>
            </div>
            <div className="flex gap-4 mb-6">
                <MetricCard title="Total Inventory" value={inventoryData.reduce((acc, item) => acc + item.current_stock, 0)} icon={Package} color="text-blue-400" />
                <MetricCard title="Total Brands" value={[...new Set(inventoryData.map(item => item.brand_name))].length} icon={Package} color="text-green-400" />
                <MetricCard title="Total Purchase Value" value={`₹${inventoryData.reduce((acc, item) => acc + item.purchase_value, 0).toLocaleString()}`} icon={DollarSign} color="text-yellow-400" />
                <MetricCard title="Low Stock Items" value={inventoryData.filter(item => item.current_stock < 10).length} icon={AlertTriangle} color="text-red-400" />
            </div>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6">
                <div className="overflow-x-auto">
                    <table className="w-full text-left">
                        <thead className="bg-white/10">
                            <tr className="border-b border-white/20">
                                <th className="py-3 px-4 text-gray-300 font-semibold">Brand</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">SKU</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Current Inventory</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Unit Price</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Purchase Price</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Adjustments</th>
                                <th className="py-3 px-4 text-gray-300 font-semibold">Last Updated</th>
                            </tr>
                        </thead>
                        <tbody>
                            {inventoryData.map((item, index) => (
                                <tr key={index} className={`border-b border-white/10 ${item.current_stock < 10 ? 'text-red-400' : ''}`}>
                                    <td className="py-3 px-4">{item.brand_name}</td>
                                    <td className="py-3 px-4">{item.sku_size}</td>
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
            </div>
        </div>
    );
};

export default InventorySummaryView;