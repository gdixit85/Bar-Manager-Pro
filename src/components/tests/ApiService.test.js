import { apiService } from '../../BarManagementDashboard';

// Mock fetch globally
global.fetch = jest.fn();

describe('apiService', () => {
  beforeEach(() => {
    fetch.mockClear();
  });

  describe('request method', () => {
    it('makes a successful GET request', async () => {
      const mockResponse = { data: 'test' };
      fetch.mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
        headers: new Headers({ 'content-type': 'application/json' }),
      });

      const result = await apiService.request('/test');

      expect(fetch).toHaveBeenCalledWith('http://localhost:5000/test', {
        credentials: 'include',
      });
      expect(result).toEqual(mockResponse);
    });

    it('makes a successful POST request with JSON', async () => {
      const mockResponse = { success: true };
      const body = { key: 'value' };
      fetch.mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
        headers: new Headers({ 'content-type': 'application/json' }),
      });

      const result = await apiService.post('/test', body);

      expect(fetch).toHaveBeenCalledWith('http://localhost:5000/test', {
        credentials: 'include',
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      expect(result).toEqual(mockResponse);
    });

    it('makes a successful POST request with form data', async () => {
      const mockResponse = { success: true };
      const body = new URLSearchParams({ key: 'value' });
      fetch.mockResolvedValueOnce({
        ok: true,
        text: () => Promise.resolve('success'),
        headers: new Headers(),
      });

      const result = await apiService.post('/test', body, 'application/x-www-form-urlencoded');

      expect(fetch).toHaveBeenCalledWith('http://localhost:5000/test', {
        credentials: 'include',
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: body,
      });
      expect(result).toBe('success');
    });

    it('handles HTTP errors', async () => {
      const errorMessage = 'Not found';
      fetch.mockResolvedValueOnce({
        ok: false,
        status: 404,
        json: () => Promise.resolve({ error: errorMessage }),
        headers: new Headers({ 'content-type': 'application/json' }),
      });

      await expect(apiService.request('/test')).rejects.toThrow(errorMessage);
    });

    it('handles network errors', async () => {
      const networkError = new Error('Network error');
      fetch.mockRejectedValueOnce(networkError);

      await expect(apiService.request('/test')).rejects.toThrow('Network error');
    });

    it('handles responses without content-type header', async () => {
      fetch.mockResolvedValueOnce({
        ok: true,
        text: () => Promise.resolve('plain text'),
        headers: new Headers(),
      });

      const result = await apiService.request('/test');

      expect(result).toBe('plain text');
    });
  });

  describe('convenience methods', () => {
    it('get calls request with correct parameters', async () => {
      const mockResponse = { data: 'test' };
      fetch.mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
        headers: new Headers({ 'content-type': 'application/json' }),
      });

      const result = await apiService.get('/test');

      expect(fetch).toHaveBeenCalledWith('http://localhost:5000/test', {
        credentials: 'include',
      });
      expect(result).toEqual(mockResponse);
    });

    it('post calls request with correct parameters', async () => {
      const mockResponse = { success: true };
      const body = { key: 'value' };
      fetch.mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
        headers: new Headers({ 'content-type': 'application/json' }),
      });

      const result = await apiService.post('/test', body);

      expect(fetch).toHaveBeenCalledWith('http://localhost:5000/test', {
        credentials: 'include',
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      expect(result).toEqual(mockResponse);
    });
  });
});