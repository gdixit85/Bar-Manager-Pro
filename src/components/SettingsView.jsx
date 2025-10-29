import React, { useState, useEffect } from 'react';
import { apiService, showToast } from '../apiService';
import BackupRestoreView from './BackupRestoreView';

const GeneralSettings = () => {
    const [settings, setSettings] = useState({
        vat_rate: '10',
        low_stock_threshold: '10',
    });
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        const fetchSettings = async () => {
            try {
                const data = await apiService.get('/settings');
                setSettings({
                    vat_rate: data.vat_rate || '10',
                    low_stock_threshold: data.low_stock_threshold || '10',
                });
            } catch (error) {
                showToast('Failed to load settings', 'error');
            } finally {
                setLoading(false);
            }
        };
        fetchSettings();
    }, []);

    const handleInputChange = (field, value) => {
        setSettings(prev => ({ ...prev, [field]: value }));
    };

    const saveSettings = async () => {
        setSaving(true);
        try {
            const payload = new URLSearchParams();
            payload.append('vat_rate', settings.vat_rate);
            payload.append('low_stock_threshold', settings.low_stock_threshold);
            await apiService.post('/settings', payload, 'application/x-www-form-urlencoded');
            showToast('Settings saved successfully', 'success');
        } catch (error) {
            showToast('Failed to save settings', 'error');
        } finally {
            setSaving(false);
        }
    };

    if (loading) {
        return <div className="text-center py-8">Loading settings...</div>;
    }

    return (
        <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                    <label className="block text-sm font-semibold text-gray-300 mb-2">VAT Rate (%)</label>
                    <input
                        type="number"
                        min="0"
                        step="0.01"
                        className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                        value={settings.vat_rate}
                        onChange={(e) => handleInputChange('vat_rate', e.target.value)}
                    />
                </div>
                <div>
                    <label className="block text-sm font-semibold text-gray-300 mb-2">Low Stock Threshold</label>
                    <input
                        type="number"
                        min="0"
                        className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                        value={settings.low_stock_threshold}
                        onChange={(e) => handleInputChange('low_stock_threshold', e.target.value)}
                    />
                </div>
            </div>
            <div className="mt-6">
                <button
                    onClick={saveSettings}
                    disabled={saving}
                    className="bg-[#D4AF37] text-black px-6 py-2 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50"
                >
                    {saving ? 'Saving...' : 'Save Settings'}
                </button>
            </div>
        </div>
    );
};

const SettingsView = () => {
    const [activeTab, setActiveTab] = useState('general');

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">Settings</h2>
            <div className="flex border-b border-white/20 mb-6">
                <button
                    onClick={() => setActiveTab('general')}
                    className={`px-4 py-2 font-semibold ${activeTab === 'general' ? 'text-[#D4AF37] border-b-2 border-[#D4AF37]' : 'text-gray-400'}`}
                >
                    General
                </button>
                <button
                    onClick={() => setActiveTab('backup')}
                    className={`px-4 py-2 font-semibold ${activeTab === 'backup' ? 'text-[#D4AF37] border-b-2 border-[#D4AF37]' : 'text-gray-400'}`}
                >
                    Backup & Restore
                </button>
            </div>

            {activeTab === 'general' && <GeneralSettings />}
            {activeTab === 'backup' && <BackupRestoreView />}
        </div>
    );
};

export default SettingsView;