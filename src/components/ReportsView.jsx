import React, { useState } from 'react';
import Select from 'react-select';
import { apiService, showToast } from '../apiService';
import { customSelectStyles } from '../components/customSelectStyles';

const ReportsView = () => {
    const [reportType, setReportType] = useState('sales');
    const [startDate, setStartDate] = useState('');
    const [endDate, setEndDate] = useState('');
    const [month, setMonth] = useState('');
    const [reportData, setReportData] = useState([]);
    const [loading, setLoading] = useState(false);

    const reportTypeOptions = [
        { value: 'sales', label: 'Sales Report' },
        { value: 'inventory', label: 'Inventory Report' },
        { value: 'purchases', label: 'Purchases Report' },
        { value: 'adjustments', label: 'Adjustments Report' },
        { value: 'monthly', label: 'Monthly Report' },
    ];

    const generateReport = async () => {
        if (reportType === 'monthly') {
            if (!month) {
                showToast('Please select a month.', 'error');
                return;
            }
            setLoading(true);
            try {
                const [year, monthNum] = month.split('-');
                
                // 1. Call the API. We no longer pass 'blob'.
                //    apiService will parse the JSON response automatically.
                const response = await apiService.post(
                    '/reports',
                    new URLSearchParams({ month: `${year}-${monthNum}` }),
                    'application/x-www-form-urlencoded'
                );

                // 2. Check for the download_url in the JSON response
                if (response && response.download_url) {
                    // 3. Create a link, set its href to the URL, and click it.
                    const link = document.createElement('a');
                    
                    // The URL is relative, e.g., "reports/report_...xlsx"
                    link.href = response.download_url;
                    
                    // Use the friendly download name from the server
                    link.setAttribute('download', response.download_name || 'monthly-report.xlsx');
                    
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);
                } else {
                    // This will catch errors returned as JSON, e.g., {"error": "..."}
                    throw new Error(response.error || 'Failed to get download link from server.');
                }

            } catch (error) {
                // 'error' will now be a proper error object from apiService
                showToast(error.message || 'Failed to generate monthly report', 'error');
            } finally {
                setLoading(false);
            }
        } else {
            if (!startDate || !endDate) {
                showToast('Please select both start and end dates.', 'error');
                return;
            }
            setLoading(true);
            try {
                const response = await apiService.get(`/reports/${reportType}?start_date=${startDate}&end_date=${endDate}`);
                setReportData(response);
            } catch (error) {
                showToast('Failed to generate report', 'error');
            } finally {
                setLoading(false);
            }
        }
    };

    const exportReport = () => {
        if (reportData.length === 0) {
            showToast('No data to export', 'error');
            return;
        }

        const csvContent = [
            Object.keys(reportData[0]).join(','),
            ...reportData.map(row => Object.values(row).join(','))
        ].join('\n');

        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', `${reportType}_report_${startDate}_to_${endDate}.csv`);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Reports</h2>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6 mb-6">
                <div className="flex gap-4 items-end mb-6">
                    <div>
                        <label className="block text-sm font-semibold text-gray-300 mb-2">Report Type</label>
                        <Select
                            styles={customSelectStyles}
                            options={reportTypeOptions}
                            value={reportTypeOptions.find(r => r.value === reportType)}
                            onChange={(selected) => setReportType(selected.value)}
                        />
                    </div>
                    {reportType === 'monthly' ? (
                        <div>
                            <label className="block text-sm font-semibold text-gray-300 mb-2">Select Month</label>
                            <input
                                type="month"
                                className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                                value={month}
                                onChange={(e) => setMonth(e.target.value)}
                            />
                        </div>
                    ) : (
                        <>
                            <div>
                                <label className="block text-sm font-semibold text-gray-300 mb-2">Start Date</label>
                                <input
                                    type="date"
                                    className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                                    value={startDate}
                                    onChange={(e) => setStartDate(e.target.value)}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-semibold text-gray-300 mb-2">End Date</label>
                                <input
                                    type="date"
                                    className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                                    value={endDate}
                                    onChange={(e) => setEndDate(e.target.value)}
                                />
                            </div>
                        </>
                    )}
                    <div className="flex items-end">
                        <button
                            onClick={generateReport}
                            disabled={loading}
                            className="w-full bg-[#D4AF37] text-black px-4 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50"
                        >
                            {loading ? 'Generating...' : 'Generate Report'}
                        </button>
                    </div>
                </div>

                {reportData.length > 0 && (
                    <div className="mb-4">
                        <button
                            onClick={exportReport}
                            className="bg-green-500 text-white px-4 py-2 rounded-lg hover:bg-green-600"
                        >
                            Export to CSV
                        </button>
                    </div>
                )}

                {reportData.length > 0 && (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left">
                            <thead>
                                <tr className="border-b border-white/20">
                                    {Object.keys(reportData[0]).map(key => (
                                        <th key={key} className="py-3 px-4 text-gray-300 font-semibold capitalize">
                                            {key.replace(/_/g, ' ')}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {reportData.map((row, index) => (
                                    <tr key={index} className="border-b border-white/10">
                                        {Object.values(row).map((value, i) => (
                                            <td key={i} className="py-3 px-4">{value}</td>
                                        ))}
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
};

export default ReportsView;