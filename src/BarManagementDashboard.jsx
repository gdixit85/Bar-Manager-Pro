import React, { useState, useEffect, useCallback, useMemo, lazy, Suspense, memo } from 'react';
import Select from 'react-select';
import CreatableSelect from 'react-select/creatable';
import { ToastContainer, toast as customToast } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import {
    Home, Package, ShoppingCart, FileText, TrendingUp, LogOut, Plus, Minus, AlertTriangle,
    CheckCircle, X, Calendar, DollarSign, TrendingDown, BarChart3, Settings, Upload,
    Download, ChevronDown, ChevronRight
} from 'lucide-react';

import { apiService, showToast } from './apiService';
import { MetricCard } from './components/MetricCard';
import { SalesEntryRow } from './components/SalesEntryRow';
import SalesEntryView from './components/SalesEntryView';

const API_BASE_URL = 'http://localhost:5000';

// #region --- Lazy Loaded View Components ---

const InventorySummaryView = lazy(() => import('./components/InventorySummaryView'));
const PurchasesView = lazy(() => import('./components/PurchasesView'));
const AdjustmentsView = lazy(() => import('./components/AdjustmentsView'));
const ReportsView = lazy(() => import('./components/ReportsView'));
const SettingsView = lazy(() => import('./components/SettingsView'));
const BrandsView = lazy(() => import('./components/BrandsView'));
const EditDayView = lazy(() => import('./components/EditDayView'));
const ImportView = lazy(() => import('./components/ImportView'));

const LoadingSpinner = () => (
    <div className="flex items-center justify-center py-8">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-[#D4AF37]"></div>
        <span className="ml-2 text-gray-300">Loading...</span>
    </div>
);

// #endregion

// #region --- View Components ---

const DashboardView = memo(({ data: metrics, config }) => {
    if (!metrics) {
        return <div className="text-center py-8">Loading dashboard data...</div>;
    }

    return (
        <div>
            <h2 className="text-3xl font-bold mb-8">{config.barName} - {config.dashboardTitle} Overview</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-8">
                <MetricCard title="Today's Revenue" value={`₹${(metrics.todayRevenue || 0).toLocaleString()}`} icon={DollarSign} color="text-green-400" />
                <MetricCard title="Previous Day Revenue" value={`₹${(metrics.previousDayRevenue || 0).toLocaleString()}`} icon={TrendingDown} />
                <MetricCard title="Monthly Revenue" value={`₹${(metrics.monthlyRevenue || 0).toLocaleString()}`} icon={TrendingUp} />
                <MetricCard title="Monthly Tax (VAT)" value={`₹${(metrics.monthlyTax || 0).toLocaleString()}`} icon={BarChart3} />
                <MetricCard title="Low Stock Alerts" value={(metrics.lowStockAlerts || []).length} icon={AlertTriangle} color="text-red-400" />
                <MetricCard title="Expiry Alerts" value={(metrics.expiryAlerts || []).length} icon={AlertTriangle} color="text-yellow-400" />
            </div>
            <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-6">
                <h3 className="text-xl font-semibold mb-4">Revenue Trend (Last 12 Months)</h3>
                <ResponsiveContainer width="100%" height={300}>
                    <BarChart data={metrics.revenueTrend || []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                        <XAxis dataKey="month" stroke="#9CA3AF" />
                        <YAxis stroke="#9CA3AF" />
                        <Tooltip contentStyle={{ backgroundColor: '#1A1F26', border: '1px solid rgba(255,255,255,0.2)' }} />
                        <Bar dataKey="revenue" fill="#D4AF37" />
                    </BarChart>
                </ResponsiveContainer>
            </div>
        </div>
    );
});

// #endregion

// #region --- Main Application Component ---

const BarManagementDashboard = () => {
    const [activeView, setActiveView] = useState('dashboard');
    const [openMenu, setOpenMenu] = useState(null);
    const [isAuthenticated, setIsAuthenticated] = useState(false);
    const [loading, setLoading] = useState(true);
    const [dashboardData, setDashboardData] = useState(null);
    const [brands, setBrands] = useState([]);
    const [pin, setPin] = useState('');
    const [loginLoading, setLoginLoading] = useState(false);
    const [loginError, setLoginError] = useState('');
    const [config, setConfig] = useState({ barName: 'Bar Manager', dashboardTitle: 'Dashboard' });

    // Rename for clarity, its purpose is to refresh all key data
    const refreshData = useCallback(async () => {
        try {
            const data = await apiService.get('/dashboard');
            setDashboardData(data);
            if (data.brands) setBrands(data.brands);
            setIsAuthenticated(true);
        } catch (error) {
            setIsAuthenticated(false);
        } finally {
            // You might want a different loading state for refreshes vs initial load
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        const fetchConfig = async () => {
            try {
                const configData = await apiService.get('/api/config');
                setConfig(configData);
            } catch (error) {
                console.error("Failed to load config:", error);
            }
        };

        refreshData();
        fetchConfig();
    }, [refreshData]);


    useEffect(() => {
        localStorage.setItem('barNavState', JSON.stringify({ activeView, openMenu }));
    }, [activeView, openMenu]);

    const handleLogin = async (e) => {
        e.preventDefault();
        setLoginLoading(true);
        setLoginError('');
        try {
            const response = await apiService.post('/login', new URLSearchParams({ pin }));
            if (response.success && response.dashboardData) {
                setDashboardData(response.dashboardData);
                if (response.dashboardData.brands) setBrands(response.dashboardData.brands);
                setIsAuthenticated(true);
                setPin('');
                showToast('Login successful', 'success');
            } else {
                throw new Error(response.error || 'Login failed');
            }
        } catch (error) {
            setLoginError(error.message || 'Invalid PIN');
        } finally {
            setLoginLoading(false);
        }
    };

    const handleLogout = async () => {
        try {
            await apiService.post('/logout');
            setIsAuthenticated(false);
            setDashboardData(null);
            showToast('Logged out successfully', 'success');
        } catch (error) { /* Handled by apiService */ }
    };

    const renderActiveView = () => {
        switch (activeView) {
            case 'dashboard': return <DashboardView data={dashboardData} config={config} />;
            case 'sales': return <SalesEntryView brands={brands} onSaleSuccess={refreshData} />;
            case 'inventory':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <InventorySummaryView brands={brands} />
                    </Suspense>
                );
            case 'purchases':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <PurchasesView brands={brands} onPurchaseSuccess={refreshData} />
                    </Suspense>
                );
            case 'adjustments':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <AdjustmentsView brands={brands} onAdjustmentSuccess={refreshData} />
                    </Suspense>
                );
            case 'reports':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <ReportsView />
                    </Suspense>
                );
            case 'settings':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <SettingsView />
                    </Suspense>
                );
            case 'brands':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <BrandsView onBrandsUpdate={refreshData} />
                    </Suspense>
                );
            case 'edit_day':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <EditDayView brands={brands} onDayUpdate={refreshData} />
                    </Suspense>
                );
            case 'import':
                return (
                    <Suspense fallback={<LoadingSpinner />}>
                        <ImportView onImportSuccess={refreshData} />
                    </Suspense>
                );
            default: return <DashboardView data={dashboardData} config={config} />;
        }
    };

    if (loading) {
        return <div className="min-h-screen bg-[#0F1419] flex items-center justify-center text-white text-xl">Loading...</div>;
    }

    if (!isAuthenticated) {
        return (
            <div className="min-h-screen bg-[#0F1419] flex items-center justify-center">
                <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-8 w-full max-w-md">
                    <h2 className="text-2xl font-bold text-white mb-2 text-center">Bar Manager Pro</h2>
                    <p className="text-gray-400 text-center mb-6">Enter your PIN to continue</p>
                    <form onSubmit={handleLogin}>
                        <div className="mb-6">
                            <label htmlFor="pin-input" className="block text-sm font-semibold text-gray-300 mb-2">PIN</label>
                            <input
                                id="pin-input"
                                type="password"
                                inputMode="numeric"
                                pattern="[0-9]*"
                                maxLength={6}
                                value={pin}
                                onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
                                className="bg-white/5 border border-white/20 rounded-lg px-4 py-3 text-white w-full text-center text-2xl tracking-widest"
                                placeholder="••••"
                                autoFocus
                                required
                            />
                        </div>
                        <button type="submit" disabled={loginLoading || pin.length < 4} className="w-full bg-[#D4AF37] text-black px-4 py-3 rounded-lg hover:bg-[#B8952A] font-semibold disabled:opacity-50">
                            {loginLoading ? 'Logging in...' : 'Unlock'}
                        </button>
                        {loginError && <p className="text-red-400 text-sm text-center mt-4">{loginError}</p>}
                    </form>
                </div>
            </div>
        );
    }

    const navItems = [
        { id: 'dashboard', label: 'Dashboard', icon: Home },
        { id: 'sales', label: 'Sales Entry', icon: ShoppingCart },
        {
            id: 'inventory_menu', label: 'Inventory', icon: Package, children: [
                { id: 'inventory', label: 'Summary', icon: Package },
                { id: 'purchases', label: 'Purchases', icon: Plus },
                { id: 'adjustments', label: 'Adjustments', icon: Minus },
            ]
        },
        { id: 'reports', label: 'Reports', icon: FileText },
        {
            id: 'settings_menu', label: 'Settings', icon: Settings, children: [
                { id: 'settings', label: 'General', icon: Settings },
                { id: 'brands', label: 'Brands & SKUs', icon: Package },
                { id: 'edit_day', label: 'Edit Day', icon: Calendar },
                { id: 'import', label: 'Import Data', icon: Upload }
            ]
        }
    ];

    return (
        <div className="min-h-screen bg-[#0F1419] text-white flex">
            <aside className="w-64 bg-[#1A1F26] border-r border-white/20 p-6 flex flex-col flex-shrink-0">
                {/* Navigation Section */}
                <nav className="space-y-2">
                    <div className="flex items-center p-3">
                        <h1 className="text-2xl font-bold text-[#D4AF37]">
                            Bar Manager PRO
                        </h1>
                    </div>
                    {navItems.map((item) => (
                        <div key={item.id}>
                            <button
                                onClick={() => item.children ? setOpenMenu(openMenu === item.id ? null : item.id) : setActiveView(item.id)}
                                className={`w-full flex items-center justify-between p-3 rounded-lg transition-colors ${item.children
                                    ? item.children.some((child) => activeView === child.id)
                                    : activeView === item.id
                                        ? 'bg-[#D4AF37] text-black'
                                        : 'hover:bg-white/10'
                                    }`}
                            >
                                <div className="flex items-center"><item.icon className="w-5 h-5 mr-3" />{item.label}</div>
                                {item.children && (openMenu === item.id ? <ChevronDown /> : <ChevronRight />)}
                            </button>
                            {item.children && openMenu === item.id && (
                                <div className="pl-4 mt-2 space-y-2">
                                    {item.children.map(child => (
                                        <button key={child.id} onClick={() => setActiveView(child.id)} className={`w-full flex items-center p-3 rounded-lg transition-colors ${activeView === child.id ? 'bg-[#D4AF37] text-black' : 'hover:bg-white/10'}`}>
                                            <child.icon className="w-5 h-5 mr-3" />{child.label}
                                        </button>
                                    ))}
                                </div>
                            )}
                        </div>
                    ))}
                    <button onClick={handleLogout} className="w-full flex items-center p-3 text-red-400 hover:bg-red-500/20 rounded-lg">
                        <LogOut className="w-5 h-5 mr-3" /> Logout
                    </button>
                </nav>
            </aside>

            <div className="flex-1 flex flex-col overflow-y-auto">
                <main className="flex-1 p-8">
                    <ToastContainer />
                    {renderActiveView()}
                </main>
            </div>
        </div>
    );
};

export default BarManagementDashboard;
// #endregion