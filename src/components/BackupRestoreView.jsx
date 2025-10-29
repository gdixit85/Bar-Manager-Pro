import React, { useState } from 'react';
import { apiService, showToast } from '../apiService';
import { Download, Upload } from 'lucide-react';

const BackupRestoreView = () => {
    const [restoreFile, setRestoreFile] = useState(null);
    const [isBackingUp, setIsBackingUp] = useState(false);
    const [isRestoring, setIsRestoring] = useState(false);

    const handleFileChange = (event) => {
        const file = event.target.files[0];
        if (file && (file.name.endsWith('.db') || file.name.endsWith('.sqlite'))) {
            setRestoreFile(file);
        } else {
            showToast('Please select a valid .db or .sqlite database file.', 'error');
            event.target.value = null;
        }
    };

    const handleBackup = async () => {
        setIsBackingUp(true);
        try {
            const response = await apiService.get('/settings/backup', { responseType: 'blob' });
            const url = window.URL.createObjectURL(new Blob([response]));
            const link = document.createElement('a');
            const formattedDate = new Date().toISOString().slice(0, 10);
            link.href = url;
            link.setAttribute('download', `bar_management_backup_${formattedDate}.db`);
            document.body.appendChild(link);
            link.click();
            link.remove();
            showToast('Database backup successful!', 'success');
        } catch (error) {
            // Error is handled by apiService
        } finally {
            setIsBackingUp(false);
        }
    };

    const handleRestore = async () => {
        if (!restoreFile) {
            showToast('Please select a file to restore.', 'error');
            return;
        }

        if (!window.confirm('Are you sure you want to restore the database? This will overwrite all current data and cannot be undone.')) {
            return;
        }

        setIsRestoring(true);
        const formData = new FormData();
        formData.append('restore_file', restoreFile);

        try {
            const result = await apiService.post('/settings/restore', formData, 'multipart/form-data');
            if (result.success) {
                showToast('Database restored successfully! The application will now reload.', 'success');
                setTimeout(() => window.location.reload(), 2000);
            }
        } catch (error) {
            // Error is handled by apiService
        } finally {
            setIsRestoring(false);
        }
    };

    return (
        <div className="space-y-8">
            <div>
                <h3 className="text-xl font-semibold mb-4">Database Backup</h3>
                <p className="text-gray-400 mb-4">
                    Download a backup of the current database. Keep this file in a safe place.
                </p>
                <button
                    onClick={handleBackup}
                    disabled={isBackingUp}
                    className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 font-semibold disabled:opacity-50 flex items-center"
                >
                    <Download className="w-5 h-5 mr-2" />
                    {isBackingUp ? 'Backing up...' : 'Backup Database'}
                </button>
            </div>

            <div className="border-t border-white/20 pt-8">
                <h3 className="text-xl font-semibold mb-4">Database Restore</h3>
                <p className="text-gray-400 mb-4">
                    Restore the database from a backup file. This will overwrite all existing data.
                </p>
                <div className="flex items-center gap-4">
                    <input
                        type="file"
                        onChange={handleFileChange}
                        accept=".db,.sqlite"
                        className="file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-white/10 file:text-white hover:file:bg-white/20"
                    />
                    <button
                        onClick={handleRestore}
                        disabled={!restoreFile || isRestoring}
                        className="bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-700 font-semibold disabled:opacity-50 flex items-center"
                    >
                        <Upload className="w-5 h-5 mr-2" />
                        {isRestoring ? 'Restoring...' : 'Restore Database'}
                    </button>
                </div>
                <p className="text-red-400 mt-4 text-sm font-semibold">
                    Warning: Restoring will replace your current database. This action cannot be undone.
                </p>
            </div>
        </div>
    );
};

export default BackupRestoreView;