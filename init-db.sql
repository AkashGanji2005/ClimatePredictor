-- ClimaRisk Database Initialization
-- Create PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- Create schema for climate data
CREATE SCHEMA IF NOT EXISTS climate;

-- Weather data table
CREATE TABLE IF NOT EXISTS climate.weather_data (
    id SERIAL PRIMARY KEY,
    location GEOGRAPHY(POINT, 4326) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    temperature REAL,
    precipitation REAL,
    pressure REAL,
    humidity REAL,
    wind_speed REAL,
    wind_direction REAL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Risk assessments table
CREATE TABLE IF NOT EXISTS climate.risk_assessments (
    id SERIAL PRIMARY KEY,
    location GEOGRAPHY(POINT, 4326) NOT NULL,
    overall_score REAL NOT NULL,
    flood_score REAL NOT NULL,
    heat_score REAL NOT NULL,
    assessment_date TIMESTAMPTZ DEFAULT NOW(),
    model_version VARCHAR(50),
    features JSONB
);

-- Land cover data table
CREATE TABLE IF NOT EXISTS climate.land_cover (
    id SERIAL PRIMARY KEY,
    location GEOGRAPHY(POINT, 4326) NOT NULL,
    impervious_pct REAL,
    forest_pct REAL,
    water_pct REAL,
    elevation REAL,
    slope REAL,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Create spatial indexes
CREATE INDEX IF NOT EXISTS idx_weather_location ON climate.weather_data USING GIST(location);
CREATE INDEX IF NOT EXISTS idx_weather_timestamp ON climate.weather_data(timestamp);
CREATE INDEX IF NOT EXISTS idx_risk_location ON climate.risk_assessments USING GIST(location);
CREATE INDEX IF NOT EXISTS idx_landcover_location ON climate.land_cover USING GIST(location);

-- Insert some sample data
INSERT INTO climate.land_cover (location, impervious_pct, forest_pct, water_pct, elevation, slope) VALUES
(ST_GeogFromText('POINT(-74.0060 40.7128)'), 75.0, 15.0, 10.0, 10.0, 2.0),  -- NYC
(ST_GeogFromText('POINT(-118.2437 34.0522)'), 65.0, 20.0, 5.0, 100.0, 5.0), -- LA
(ST_GeogFromText('POINT(-87.6298 41.8781)'), 70.0, 18.0, 12.0, 180.0, 1.0), -- Chicago
(ST_GeogFromText('POINT(-95.3698 29.7604)'), 60.0, 25.0, 15.0, 15.0, 1.0);  -- Houston

COMMIT; 