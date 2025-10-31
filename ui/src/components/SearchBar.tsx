import React, { useState } from 'react';

interface SearchBarProps {
  onSearch: (query: string) => void;
}

const SearchBar: React.FC<SearchBarProps> = ({ onSearch }) => {
  const [query, setQuery] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) {
      onSearch(query.trim());
    }
  };

  const handleSampleLocation = (lat: number, lon: number, name: string) => {
    const coords = `${lat},${lon}`;
    setQuery(coords);
    onSearch(coords);
  };

  return (
    <div className="search-bar">
      <form onSubmit={handleSubmit} className="search-form">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Enter coordinates (lat,lon) e.g., 40.7128,-74.0060"
          className="search-input"
        />
        <button type="submit" className="search-button">
          Search
        </button>
      </form>
      
      <div className="sample-locations">
        <span className="sample-label">Quick locations:</span>
        <button
          type="button"
          className="sample-button"
          onClick={() => handleSampleLocation(40.7128, -74.0060, 'NYC')}
        >
          NYC
        </button>
        <button
          type="button"
          className="sample-button"
          onClick={() => handleSampleLocation(34.0522, -118.2437, 'LA')}
        >
          Los Angeles
        </button>
        <button
          type="button"
          className="sample-button"
          onClick={() => handleSampleLocation(41.8781, -87.6298, 'Chicago')}
        >
          Chicago
        </button>
        <button
          type="button"
          className="sample-button"
          onClick={() => handleSampleLocation(25.7617, -80.1918, 'Miami')}
        >
          Miami
        </button>
      </div>
    </div>
  );
};

export default SearchBar; 