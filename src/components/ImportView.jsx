import React, { useState } from 'react';
import { apiService, showToast, API_BASE_URL } from '../apiService';

const ImportView = ({ onImportSuccess }) => {
    const [selectedFile, setSelectedFile] = useState(null);
    const [importing, setImporting] = useState(false);
    const [validationErrors, setValidationErrors] = useState([]);
    const [previewData, setPreviewData] = useState(null);

    const handleFileSelect = (event) => {
        const file = event.target.files[0];
        if (file && file.name.endsWith('.xlsx')) {
            setSelectedFile(file);
            setValidationErrors([]);
            previewFile(file);
        } else {
            showToast('Please select a valid .xlsx file', 'error');
        }
    };

    const previewFile = async (file) => {
        const formData = new FormData();
        formData.append('file', file);
        try {
            const data = await apiService.post('/preview_import', formData);
            setPreviewData(data);
        } catch (error) {
            showToast('Failed to preview file', 'error');
        }
    };

    const validateAndImport = async () => {
        if (!selectedFile) return;
        setImporting(true);
        setValidationErrors([]);
        const formData = new FormData();
        formData.append('file', selectedFile);
        try {
            const result = await apiService.post('/import_data', formData);
            showToast(result.message || 'Data imported successfully!', 'success');
            setSelectedFile(null);
            setPreviewData(null);
            setValidationErrors([]);
            if (onImportSuccess) onImportSuccess();
        } catch (error) {
            try {
                const parsedError = JSON.parse(error.message);
                if (parsedError.errors) {
                    setValidationErrors(parsedError.errors);
                    showToast('Validation failed. Please check errors below.', 'error');
                } else {
                    showToast(parsedError.error || 'Import failed', 'error');
                }
            } catch (e) {
                showToast(error.message || 'An unexpected error occurred.', 'error');
            }
        } finally {
            setImporting(false);
        }
    };

    const downloadTemplate = () => {
        const link = document.createElement('a');
        link.href = `${API_BASE_URL}/import_template.xlsx`;
        link.download = 'import_template.xlsx';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Import Data</h2>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6">
                <div className="mb-6">
                    <h3 className="text-xl font-semibold mb-4">Import Instructions</h3>
                    <ul className="list-disc list-inside text-gray-300 space-y-2 mb-4">
                        <li>Download the template file and fill in your data</li>
                        <li>Brand column: Enter brand names</li>
                        <li>Size columns (330ml, 650ml, etc.): Enter data in format "Purchase Price: X, Sale Price: Y, Stock: Z"</li>
                        <li>Example: "Purchase Price: 100, Sale Price: 150, Stock: 20"</li>
                        <li>Leave cells empty if no data for that size</li>
                    </ul>
                    <button
                        onClick={downloadTemplate}
                        className="bg-blue-500 text-white px-4 py-2 rounded-lg hover:bg-blue-600"
                    >
                        Download Template
                    </button>
                </div>

                <div className="mb-6">
                    <label className="block text-sm font-semibold text-gray-300 mb-2">Select Excel File (.xlsx)</label>
                    <input
                        type="file"
                        accept=".xlsx"
                        onChange={handleFileSelect}
                        className="bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white w-full"
                    />
                </div>

                {previewData && (
                    <div className="mb-6">
                        <h3 className="text-xl font-semibold mb-4">Preview</h3>
                        <div className="overflow-x-auto">
                            <table className="w-full text-left">
                                <thead>
                                    <tr className="border-b border-white/20">
                                        {previewData.headers.map((header, index) => (
                                            <th key={index} className="py-3 px-4 text-gray-300 font-semibold">{header}</th>
                                        ))}
                                    </tr>
                                </thead>
                                <tbody>
                                    {previewData.rows.slice(0, 5).map((row, index) => (
                                        <tr key={index} className="border-b border-white/10">
                                            {row.map((cell, i) => (
                                                <td key={i} className="py-3 px-4">{cell || '-'}</td>
                                            ))}
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                )}

                {validationErrors.length > 0 && (
                    <div className="mb-6">
                        <h3 className="text-xl font-semibold mb-4 text-red-400">Validation Errors</h3>
                        <ul className="list-disc list-inside text-red-300 space-y-1">
                            {validationErrors.map((error, index) => (
                                <li key={index}>{error}</li>
                            ))}
                        </ul>
                    </div>
                )}

                <button
                    onClick={validateAndImport}
                    disabled={!selectedFile || importing}
                    className="bg-[#D4AF37] text-black px-6 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50"
                >
                    {importing ? 'Importing...' : 'Validate & Import'}
                </button>
            </div>
        </div>
    );
};

export default ImportView;