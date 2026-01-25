import React, { useState, useEffect } from 'react';
import { apiService, showToast } from '../apiService';
import BackupRestoreView from './BackupRestoreView';

const GeneralSettings = () => {
    const [settings, setSettings] = useState({
        vat_rate: '10',
        low_stock_threshold: '10',
        login_pin: '',
    });
    const [newPin, setNewPin] = useState('');
    const [showPin, setShowPin] = useState(false);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        const fetchSettings = async () => {
            try {
                const data = await apiService.get('/settings');
                setSettings({
                    vat_rate: data.vat_rate.toString(),
                    low_stock_threshold: data.low_stock_threshold.toString(),
                    login_pin: data.login_pin || '1234',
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
        // Validate new PIN if provided
        if (newPin && (!/^\d{4,6}$/.test(newPin))) {
            showToast('PIN must be 4-6 digits', 'error');
            return;
        }

        setSaving(true);
        try {
            const payload = new URLSearchParams();
            payload.append('vat_rate', settings.vat_rate);
            payload.append('low_stock_threshold', settings.low_stock_threshold);
            if (newPin) {
                payload.append('login_pin', newPin);
            }
            await apiService.post('/settings', payload, 'application/x-www-form-urlencoded');
            showToast('Settings saved successfully', 'success');

            if (newPin) {
                setSettings(prev => ({ ...prev, login_pin: newPin }));
                setNewPin('');
            }

            // Dispatch custom event to notify other components that settings have changed
            window.dispatchEvent(new CustomEvent('settingsUpdated', {
                detail: {
                    vat_rate: parseFloat(settings.vat_rate),
                    low_stock_threshold: parseInt(settings.low_stock_threshold)
                }
            }));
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
                    <label htmlFor="vat-rate" className="block text-sm font-semibold text-gray-300 mb-2">VAT Rate (%)</label>
                    <input
                        id="vat-rate"
                        type="number"
                        min="0"
                        step="0.01"
                        className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                        value={settings.vat_rate}
                        onChange={(e) => handleInputChange('vat_rate', e.target.value)}
                    />
                </div>
                <div>
                    <label htmlFor="low-stock" className="block text-sm font-semibold text-gray-300 mb-2">Low Stock Threshold</label>
                    <input
                        id="low-stock"
                        type="number"
                        min="0"
                        className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                        value={settings.low_stock_threshold}
                        onChange={(e) => handleInputChange('low_stock_threshold', e.target.value)}
                    />
                </div>
            </div>

            {/* PIN Change Section */}
            <div className="mt-6 pt-6 border-t border-white/20">
                <h3 className="text-lg font-semibold text-white mb-4">Security</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div>
                        <label className="block text-sm font-semibold text-gray-300 mb-2">Current PIN</label>
                        <div className="flex items-center gap-2">
                            <input
                                type={showPin ? "text" : "password"}
                                className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                                value={settings.login_pin}
                                disabled
                            />
                            <button
                                type="button"
                                onClick={() => setShowPin(!showPin)}
                                className="text-gray-400 hover:text-white px-3 py-2"
                            >
                                {showPin ? 'Hide' : 'Show'}
                            </button>
                        </div>
                    </div>
                    <div>
                        <label htmlFor="new-pin" className="block text-sm font-semibold text-gray-300 mb-2">New PIN (4-6 digits)</label>
                        <input
                            id="new-pin"
                            type="password"
                            inputMode="numeric"
                            pattern="[0-9]*"
                            maxLength={6}
                            className="w-full bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white"
                            value={newPin}
                            onChange={(e) => setNewPin(e.target.value.replace(/\D/g, ''))}
                            placeholder="Leave blank to keep current"
                        />
                    </div>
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
