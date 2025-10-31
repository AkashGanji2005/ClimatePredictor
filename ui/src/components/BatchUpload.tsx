import React, { useState, useRef } from 'react';
import Papa from 'papaparse';
import { Location, BatchResult } from '../types';
import { getBatchRiskPrediction, validateCoordinates, formatRiskScore, getRiskColor } from '../services/api';

interface CSVRow {
  lat: string;
  lon: string;
  [key: string]: string;
}

const BatchUpload: React.FC = () => {
  const [file, setFile] = useState<File | null>(null);
  const [processing, setProcessing] = useState(false);
  const [results, setResults] = useState<BatchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState(0);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFile = event.target.files?.[0];
    if (selectedFile) {
      if (selectedFile.type === 'text/csv' || selectedFile.name.endsWith('.csv')) {
        setFile(selectedFile);
        setError(null);
        setResults(null);
      } else {
        setError('Please select a CSV file');
      }
    }
  };

  const processFile = async () => {
    if (!file) return;

    setProcessing(true);
    setError(null);
    setProgress(0);

    try {
      // Parse CSV file
      const csvText = await file.text();
      const parseResult = Papa.parse<CSVRow>(csvText, {
        header: true,
        skipEmptyLines: true,
      });

      if (parseResult.errors.length > 0) {
        throw new Error(`CSV parsing error: ${parseResult.errors[0].message}`);
      }

      const csvData = parseResult.data;
      
      // Validate and convert coordinates
      const locations: Location[] = [];
      const invalidRows: string[] = [];

      csvData.forEach((row, index) => {
        const lat = parseFloat(row.lat);
        const lon = parseFloat(row.lon);

        if (!validateCoordinates(lat, lon)) {
          invalidRows.push(`Row ${index + 1}: Invalid coordinates (${row.lat}, ${row.lon})`);
        } else {
          locations.push({ lat, lon });
        }
      });

      if (invalidRows.length > 0) {
        throw new Error(`Invalid coordinates found:\n${invalidRows.slice(0, 5).join('\n')}${invalidRows.length > 5 ? '\n...' : ''}`);
      }

      if (locations.length === 0) {
        throw new Error('No valid coordinates found in CSV file');
      }

      if (locations.length > 100) {
        throw new Error('Maximum 100 locations allowed for batch processing');
      }

      setProgress(25);

      // Process in chunks to avoid overwhelming the API
      const chunkSize = 10;
      const chunks = [];
      for (let i = 0; i < locations.length; i += chunkSize) {
        chunks.push(locations.slice(i, i + chunkSize));
      }

      const allResults: BatchResult['results'] = [];

      for (let i = 0; i < chunks.length; i++) {
        const chunk = chunks[i];
        const chunkResults = await getBatchRiskPrediction(chunk);
        allResults.push(...chunkResults.results);
        
        // Update progress
        setProgress(25 + (i + 1) / chunks.length * 75);
        
        // Small delay to be respectful to the API
        if (i < chunks.length - 1) {
          await new Promise(resolve => setTimeout(resolve, 100));
        }
      }

      setResults({ results: allResults });
      setProgress(100);

    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error occurred');
    } finally {
      setProcessing(false);
    }
  };

  const downloadResults = () => {
    if (!results) return;

    const csvData = results.results.map(result => ({
      latitude: result.lat,
      longitude: result.lon,
      overall_risk_score: result.risk.score.toFixed(3),
      overall_risk_level: getRiskLevel(result.risk.score),
      flood_risk_score: result.risk.hazards.flood.toFixed(3),
      heat_risk_score: result.risk.hazards.heat.toFixed(3),
      top_flood_factor: result.risk.explain.flood[0]?.feature || 'N/A',
      top_heat_factor: result.risk.explain.heat[0]?.feature || 'N/A',
    }));

    const csv = Papa.unparse(csvData);
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    
    link.setAttribute('href', url);
    link.setAttribute('download', `climate_risk_results_${new Date().toISOString().split('T')[0]}.csv`);
    link.style.visibility = 'hidden';
    
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const getRiskLevel = (score: number): string => {
    if (score < 0.2) return 'Low';
    if (score < 0.4) return 'Moderate';
    if (score < 0.6) return 'High';
    if (score < 0.8) return 'Very High';
    return 'Extreme';
  };

  const clearAll = () => {
    setFile(null);
    setResults(null);
    setError(null);
    setProgress(0);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  return (
    <div className="batch-upload">
      <h3>Batch Risk Assessment</h3>
      <p>Upload a CSV file with latitude and longitude columns to assess climate risk for multiple locations.</p>

      <div className="upload-section">
        <div className="file-input-container">
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            onChange={handleFileSelect}
            className="file-input"
            id="csv-file"
          />
          <label htmlFor="csv-file" className="file-input-label">
            {file ? file.name : 'Choose CSV File'}
          </label>
        </div>

        {file && (
          <div className="file-info">
            <p>Selected: {file.name} ({(file.size / 1024).toFixed(1)} KB)</p>
            <div className="file-actions">
              <button
                onClick={processFile}
                disabled={processing}
                className="process-button"
              >
                {processing ? 'Processing...' : 'Process File'}
              </button>
              <button onClick={clearAll} className="clear-button">
                Clear
              </button>
            </div>
          </div>
        )}
      </div>

      {processing && (
        <div className="progress-section">
          <div className="progress-bar">
            <div
              className="progress-fill"
              style={{ width: `${progress}%` }}
            />
          </div>
          <p>{progress.toFixed(0)}% complete</p>
        </div>
      )}

      {error && (
        <div className="error-section">
          <h4>Error</h4>
          <pre className="error-text">{error}</pre>
        </div>
      )}

      {results && (
        <div className="results-section">
          <div className="results-header">
            <h4>Results ({results.results.length} locations)</h4>
            <button onClick={downloadResults} className="download-button">
              Download CSV
            </button>
          </div>

          <div className="results-preview">
            <div className="results-summary">
              <div className="summary-stats">
                <div className="stat">
                  <span className="stat-label">Average Risk:</span>
                  <span className="stat-value">
                    {formatRiskScore(
                      results.results.reduce((sum, r) => sum + r.risk.score, 0) / results.results.length
                    )}
                  </span>
                </div>
                <div className="stat">
                  <span className="stat-label">High Risk Locations:</span>
                  <span className="stat-value">
                    {results.results.filter(r => r.risk.score > 0.6).length}
                  </span>
                </div>
              </div>
            </div>

            <div className="results-table">
              <table>
                <thead>
                  <tr>
                    <th>Latitude</th>
                    <th>Longitude</th>
                    <th>Overall Risk</th>
                    <th>Flood Risk</th>
                    <th>Heat Risk</th>
                  </tr>
                </thead>
                <tbody>
                  {results.results.slice(0, 10).map((result, index) => (
                    <tr key={index}>
                      <td>{result.lat.toFixed(4)}</td>
                      <td>{result.lon.toFixed(4)}</td>
                      <td>
                        <span style={{ color: getRiskColor(result.risk.score) }}>
                          {formatRiskScore(result.risk.score)}
                        </span>
                      </td>
                      <td>{formatRiskScore(result.risk.hazards.flood)}</td>
                      <td>{formatRiskScore(result.risk.hazards.heat)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {results.results.length > 10 && (
                <p className="table-note">
                  Showing first 10 results. Download CSV for complete data.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      <div className="csv-format-help">
        <h4>CSV Format Requirements</h4>
        <p>Your CSV file should have columns named <code>lat</code> and <code>lon</code>:</p>
        <div className="format-example">
          <pre>
{`lat,lon
40.7128,-74.0060
34.0522,-118.2437
41.8781,-87.6298`}
          </pre>
        </div>
        <ul>
          <li>Maximum 100 locations per file</li>
          <li>Coordinates must be in decimal degrees</li>
          <li>Latitude: -90 to 90, Longitude: -180 to 180</li>
        </ul>
      </div>
    </div>
  );
};

export default BatchUpload; 