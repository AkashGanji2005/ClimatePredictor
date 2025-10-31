import axios from 'axios';
import { RiskData, Location, BatchResult } from '../types';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add request interceptor for logging
api.interceptors.request.use(
  (config) => {
    console.log(`API Request: ${config.method?.toUpperCase()} ${config.url}`);
    return config;
  },
  (error) => {
    console.error('API Request Error:', error);
    return Promise.reject(error);
  }
);

// Add response interceptor for error handling
api.interceptors.response.use(
  (response) => {
    console.log(`API Response: ${response.status} ${response.config.url}`);
    return response;
  },
  (error) => {
    console.error('API Response Error:', error.response?.data || error.message);
    
    if (error.response?.status === 500) {
      throw new Error('Server error - please try again later');
    } else if (error.response?.status === 404) {
      throw new Error('API endpoint not found');
    } else if (error.code === 'ECONNABORTED') {
      throw new Error('Request timeout - please try again');
    } else {
      throw new Error(error.response?.data?.detail || error.message || 'Unknown error');
    }
  }
);

export const checkHealth = async (): Promise<{ status: string; service: string }> => {
  const response = await api.get('/health');
  return response.data;
};

export const getRiskPrediction = async (lat: number, lon: number): Promise<RiskData> => {
  const response = await api.post('/risk', { lat, lon });
  return response.data;
};

export const getBatchRiskPrediction = async (locations: Location[]): Promise<BatchResult> => {
  const response = await api.post('/risk/batch', locations);
  return response.data;
};

// Utility function to validate coordinates
export const validateCoordinates = (lat: number, lon: number): boolean => {
  return (
    !isNaN(lat) && 
    !isNaN(lon) && 
    lat >= -90 && 
    lat <= 90 && 
    lon >= -180 && 
    lon <= 180
  );
};

// Utility function to format risk score as percentage
export const formatRiskScore = (score: number): string => {
  return `${(score * 100).toFixed(1)}%`;
};

// Utility function to get risk level color
export const getRiskColor = (score: number): string => {
  if (score < 0.2) return '#28a745'; // Green - Low risk
  if (score < 0.4) return '#ffc107'; // Yellow - Moderate risk
  if (score < 0.6) return '#fd7e14'; // Orange - High risk
  if (score < 0.8) return '#dc3545'; // Red - Very high risk
  return '#6f42c1'; // Purple - Extreme risk
};

// Utility function to get risk level text
export const getRiskLevel = (score: number): string => {
  if (score < 0.2) return 'Low';
  if (score < 0.4) return 'Moderate';
  if (score < 0.6) return 'High';
  if (score < 0.8) return 'Very High';
  return 'Extreme';
}; 