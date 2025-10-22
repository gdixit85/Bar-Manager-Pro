import { toast } from 'react-toastify';

export const API_BASE_URL = 'http://127.0.0.1:5000';

export const showToast = (message, type = 'info') => {
    const options = { theme: 'dark' };
    switch (type) {
        case 'success': toast.success(message, options); break;
        case 'error': toast.error(message, options); break;
        default: toast.info(message, options); break;
    }
};

export const apiService = {
    async request(endpoint, options = {}) {
        try {
            const response = await fetch(`${API_BASE_URL}${endpoint}`, {
                credentials: 'include',
                ...options,
            });
            if (!response.ok) {
                const errorData = await response.json().catch(() => ({ error: `HTTP error! Status: ${response.status}` }));
                throw new Error(JSON.stringify(errorData));
            }
            const contentType = response.headers.get("content-type");
            if (contentType && contentType.indexOf("application/json") !== -1) {
                return response.json();
            }
            return response.text();
        } catch (error) {
            console.error(`API call to ${endpoint} failed:`, error);
            showToast(error.message || 'An unexpected network error occurred.', 'error');
            throw error;
        }
    },
    get(endpoint) {
        return this.request(endpoint);
    },
    post(endpoint, body) {
        const options = {
            method: 'POST',
            body,
            headers: {},
        };

        if (body instanceof FormData) {
            // Let the browser set the Content-Type for FormData, which includes the boundary
        } else if (body instanceof URLSearchParams) {
            options.headers['Content-Type'] = 'application/x-www-form-urlencoded';
        } else {
            // Default to JSON
            options.headers['Content-Type'] = 'application/json';
            options.body = JSON.stringify(body);
        }
        return this.request(endpoint, options);
    }
};