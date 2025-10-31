import React, { useCallback, useEffect, useRef } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import { Location, RiskData } from '../types';
import { getRiskColor, getRiskLevel, formatRiskScore } from '../services/api';
import 'leaflet/dist/leaflet.css';

// Fix for default markers in react-leaflet
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

// Create a default marker icon
const defaultIcon = new L.Icon.Default();

interface MapComponentProps {
  onLocationSelect: (location: Location) => void;
  selectedLocation: Location | null;
  riskData: RiskData | null;
}

interface ClickHandlerProps {
  onLocationSelect: (location: Location) => void;
}

// Component to handle map clicks
function ClickHandler({ onLocationSelect }: ClickHandlerProps) {
  useMapEvents({
    click: (e) => {
      const { lat, lng } = e.latlng;
      onLocationSelect({ lat, lon: lng });
    },
  });
  return null;
}

// Create custom marker icon based on risk level
const createRiskMarker = (riskScore: number) => {
  const color = getRiskColor(riskScore);
  const size = Math.max(20, Math.min(40, riskScore * 50)); // Scale marker size with risk
  
  return L.divIcon({
    className: 'risk-marker',
    html: `
      <div style="
        background-color: ${color};
        width: ${size}px;
        height: ${size}px;
        border-radius: 50%;
        border: 3px solid white;
        box-shadow: 0 2px 4px rgba(0,0,0,0.3);
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: bold;
        font-size: 12px;
        color: white;
        text-shadow: 0 1px 2px rgba(0,0,0,0.5);
      ">
        ${Math.round(riskScore * 100)}
      </div>
    `,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
};

const MapComponent: React.FC<MapComponentProps> = ({
  onLocationSelect,
  selectedLocation,
  riskData,
}) => {
  const mapRef = useRef<any>(null);

  // Center map on CONUS
  const defaultCenter: [number, number] = [39.8283, -98.5795];
  const defaultZoom = 4;

  const handleLocationSelect = useCallback((location: Location) => {
    onLocationSelect(location);
  }, [onLocationSelect]);

  // Pan to selected location when it changes
  useEffect(() => {
    if (selectedLocation && mapRef.current) {
      const map = mapRef.current;
      if (map && map.setView) {
        map.setView([selectedLocation.lat, selectedLocation.lon], 8);
      }
    }
  }, [selectedLocation]);

  return (
    <div className="map-container">
      <MapContainer
        center={defaultCenter}
        zoom={defaultZoom}
        style={{ height: '500px', width: '100%' }}
        ref={mapRef}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        
        <ClickHandler onLocationSelect={handleLocationSelect} />
        
        {selectedLocation && (
          <Marker
            position={[selectedLocation.lat, selectedLocation.lon]}
            icon={riskData ? createRiskMarker(riskData.score) : defaultIcon}
          >
            <Popup>
              <div className="risk-popup">
                <h4>Climate Risk Assessment</h4>
                <p><strong>Location:</strong> {selectedLocation.lat.toFixed(4)}, {selectedLocation.lon.toFixed(4)}</p>
                
                {riskData ? (
                  <div>
                    <div className="overall-risk">
                      <p><strong>Overall Risk:</strong> 
                        <span style={{ color: getRiskColor(riskData.score), fontWeight: 'bold' }}>
                          {' '}{formatRiskScore(riskData.score)} ({getRiskLevel(riskData.score)})
                        </span>
                      </p>
                    </div>
                    
                    <div className="hazard-breakdown">
                      <h5>Hazard Breakdown:</h5>
                      <p>
                        <span className="flood-risk">🌊 Flood: {formatRiskScore(riskData.hazards.flood)}</span>
                      </p>
                      <p>
                        <span className="heat-risk">🔥 Heat: {formatRiskScore(riskData.hazards.heat)}</span>
                      </p>
                    </div>
                    
                    <div className="top-factors">
                      <h5>Top Risk Factors:</h5>
                      <div className="factors-list">
                        <div>
                          <strong>Flood:</strong>
                          {riskData.explain.flood.slice(0, 3).map((factor, idx) => (
                            <div key={idx} className="factor-item">
                              • {factor.feature}: {factor.value.toFixed(2)} 
                              (impact: {factor.importance > 0 ? '+' : ''}{factor.importance.toFixed(3)})
                            </div>
                          ))}
                        </div>
                        <div>
                          <strong>Heat:</strong>
                          {riskData.explain.heat.slice(0, 3).map((factor, idx) => (
                            <div key={idx} className="factor-item">
                              • {factor.feature}: {factor.value.toFixed(2)} 
                              (impact: {factor.importance > 0 ? '+' : ''}{factor.importance.toFixed(3)})
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p>Loading risk assessment...</p>
                )}
              </div>
            </Popup>
          </Marker>
        )}
      </MapContainer>
      
      <div className="map-instructions">
        <p>💡 <strong>Tip:</strong> Click anywhere on the map to assess climate risk at that location</p>
      </div>
    </div>
  );
};

export default MapComponent; 