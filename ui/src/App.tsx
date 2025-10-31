import React, { useState, useCallback } from 'react';
import MapComponent from './components/MapComponent';
import SearchBar from './components/SearchBar';
import RiskDisplay from './components/RiskDisplay';
import BatchUpload from './components/BatchUpload';
import { RiskData, Location } from './types';
import { getRiskPrediction } from './services/api';
import './App.css';

function App() {
  const [selectedLocation, setSelectedLocation] = useState<Location | null>(null);
  const [riskData, setRiskData] = useState<RiskData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showBatchUpload, setShowBatchUpload] = useState(false);

  const handleLocationSelect = useCallback(async (location: Location) => {
    setSelectedLocation(location);
    setLoading(true);
    setError(null);
    
    try {
      const risk = await getRiskPrediction(location.lat, location.lon);
      setRiskData(risk);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to get risk prediction');
      setRiskData(null);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleSearchLocation = useCallback(async (query: string) => {
    // Simple geocoding simulation - in production, use a proper geocoding service
    const coords = parseCoordinates(query);
    if (coords) {
      await handleLocationSelect(coords);
    } else {
      setError('Please enter coordinates in format "lat,lon" (e.g., "40.7128,-74.0060")');
    }
  }, [handleLocationSelect]);

  const parseCoordinates = (query: string): Location | null => {
    const parts = query.split(',').map(s => s.trim());
    if (parts.length === 2) {
      const lat = parseFloat(parts[0]);
      const lon = parseFloat(parts[1]);
      if (!isNaN(lat) && !isNaN(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180) {
        return { lat, lon };
      }
    }
    return null;
  };

  return (
    <div className="App">
      <header className="app-header">
        <h1>ClimaRisk</h1>
        <p>Climate Risk Assessment Tool</p>
      </header>

      <div className="app-controls">
        <SearchBar onSearch={handleSearchLocation} />
        <button
          className="batch-upload-btn"
          onClick={() => setShowBatchUpload(!showBatchUpload)}
        >
          {showBatchUpload ? 'Hide' : 'Show'} Batch Upload
        </button>
      </div>

      {showBatchUpload && (
        <div className="batch-upload-section">
          <BatchUpload />
        </div>
      )}

      <div className="app-content">
        <div className="map-section">
          <MapComponent
            onLocationSelect={handleLocationSelect}
            selectedLocation={selectedLocation}
            riskData={riskData}
          />
        </div>

        <div className="risk-section">
          {error && (
            <div className="error-message">
              <p>Error: {error}</p>
              <button onClick={() => setError(null)}>Dismiss</button>
            </div>
          )}

          {loading && (
            <div className="loading-message">
              <p>Loading risk assessment...</p>
            </div>
          )}

          {selectedLocation && (
            <div className="location-info">
              <h3>Selected Location</h3>
              <p>Latitude: {selectedLocation.lat.toFixed(4)}</p>
              <p>Longitude: {selectedLocation.lon.toFixed(4)}</p>
            </div>
          )}

          {riskData && !loading && (
            <RiskDisplay riskData={riskData} />
          )}

          {!selectedLocation && !loading && !error && (
            <div className="welcome-message">
              <h3>Welcome to ClimaRisk</h3>
              <p>Click on the map or search for coordinates to assess climate risk at any location.</p>
              <ul>
                <li>Click anywhere on the map to get risk assessment</li>
                <li>Use the search bar to enter specific coordinates</li>
                <li>Upload CSV files for batch analysis</li>
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default App; 