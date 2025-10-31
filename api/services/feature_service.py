import os
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any

import pandas as pd
import numpy as np
import requests
import xarray as xr
import rasterio
from rasterio.warp import transform_bounds
from rasterio.crs import CRS
from pyproj import Proj, transform
import boto3
from botocore.exceptions import ClientError

from ..utils.database import get_database_connection
from ..utils.s3_client import get_s3_client


class FeatureService:
    """Service for extracting features for risk prediction"""
    
    def __init__(self):
        self.s3_client = get_s3_client()
        self.bucket = os.getenv("S3_BUCKET", "climarisk-data")
        
    async def get_features(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Extract all features for a given location
        """
        features = {}
        
        # Get weather features
        weather_features = await self._get_weather_features(lat, lon)
        features.update(weather_features)
        
        # Get topographic features
        topo_features = await self._get_topographic_features(lat, lon)
        features.update(topo_features)
        
        # Get land cover features
        landcover_features = await self._get_landcover_features(lat, lon)
        features.update(landcover_features)
        
        return features
    
    async def _get_weather_features(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Extract weather-related features from historical and forecast data
        """
        features = {}
        
        try:
            # Get historical precipitation data (last 30 days for rolling calculations)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)
            
            # Load precipitation data from S3
            precip_data = await self._load_weather_data_from_s3(
                "precipitation", lat, lon, start_date, end_date
            )
            
            # Calculate 7-day rolling max precipitation
            if len(precip_data) >= 7:
                features["precip_7day_max"] = precip_data[-7:].max()
                features["precip_7day_mean"] = precip_data[-7:].mean()
                features["precip_30day_mean"] = precip_data.mean()
            else:
                features["precip_7day_max"] = 0.0
                features["precip_7day_mean"] = 0.0
                features["precip_30day_mean"] = 0.0
            
            # Get temperature data
            temp_data = await self._load_weather_data_from_s3(
                "temperature", lat, lon, start_date, end_date
            )
            
            # Calculate temperature anomaly vs 10-year mean (simplified: use 30-day mean as baseline)
            if len(temp_data) >= 3:
                recent_temp = temp_data[-3:].mean()  # 3-day average
                baseline_temp = temp_data.mean()  # 30-day mean as proxy for 10-year
                features["temp_anomaly_3day"] = recent_temp - baseline_temp
                features["temp_max_7day"] = temp_data[-7:].max() if len(temp_data) >= 7 else temp_data.max()
                features["temp_min_7day"] = temp_data[-7:].min() if len(temp_data) >= 7 else temp_data.min()
            else:
                features["temp_anomaly_3day"] = 0.0
                features["temp_max_7day"] = 20.0  # Default values
                features["temp_min_7day"] = 10.0
            
            # Get forecast data for next 7 days
            forecast_features = await self._get_forecast_features(lat, lon)
            features.update(forecast_features)
            
        except Exception as e:
            print(f"Error getting weather features: {e}")
            # Use default values if data unavailable
            features.update({
                "precip_7day_max": 0.0,
                "precip_7day_mean": 0.0,
                "precip_30day_mean": 0.0,
                "temp_anomaly_3day": 0.0,
                "temp_max_7day": 20.0,
                "temp_min_7day": 10.0,
                "forecast_precip_max": 0.0,
                "forecast_temp_max": 25.0
            })
        
        return features
    
    async def _load_weather_data_from_s3(self, variable: str, lat: float, lon: float, 
                                        start_date: datetime, end_date: datetime) -> np.ndarray:
        """
        Load weather data from S3 parquet files for a specific location and time range
        """
        try:
            # Generate S3 key based on date and variable
            date_str = end_date.strftime("%Y/%m")
            s3_key = f"weather/{variable}/{date_str}/data.parquet"
            
            # Download and read parquet file
            response = self.s3_client.get_object(Bucket=self.bucket, Key=s3_key)
            df = pd.read_parquet(response['Body'])
            
            # Filter by location (find nearest grid point)
            # Simplified: assume data has lat/lon columns
            if 'lat' in df.columns and 'lon' in df.columns:
                # Find nearest grid point
                distances = np.sqrt((df['lat'] - lat)**2 + (df['lon'] - lon)**2)
                nearest_idx = distances.idxmin()
                location_data = df.loc[df.index == nearest_idx]
                
                # Filter by date range
                if 'time' in location_data.columns:
                    location_data = location_data[
                        (location_data['time'] >= start_date) & 
                        (location_data['time'] <= end_date)
                    ]
                
                return location_data[variable].values
            else:
                # Return mock data if structure is different
                return np.random.normal(10, 5, 30) if variable == 'temperature' else np.random.exponential(2, 30)
                
        except (ClientError, Exception) as e:
            print(f"Error loading {variable} data from S3: {e}")
            # Return mock data
            return np.random.normal(10, 5, 30) if variable == 'temperature' else np.random.exponential(2, 30)
    
    async def _get_forecast_features(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Get forecast features from NOAA GFS data
        """
        features = {}
        
        try:
            # Simplified forecast retrieval - in production, this would query GFS data
            # For now, use mock data
            features["forecast_precip_max"] = np.random.exponential(5)
            features["forecast_temp_max"] = np.random.normal(25, 10)
            features["forecast_precip_7day"] = np.random.exponential(20)
            
        except Exception as e:
            print(f"Error getting forecast features: {e}")
            features["forecast_precip_max"] = 0.0
            features["forecast_temp_max"] = 25.0
            features["forecast_precip_7day"] = 0.0
        
        return features
    
    async def _get_topographic_features(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Get elevation and topographic features
        """
        features = {}
        
        try:
            # Simplified elevation lookup - in production, use DEM data
            # Mock elevation based on lat/lon (higher elevation in mountainous regions)
            if -120 < lon < -100 and 35 < lat < 45:  # Rockies region
                elevation = np.random.normal(2000, 500)
            elif -80 < lon < -75 and 35 < lat < 40:  # Appalachians
                elevation = np.random.normal(800, 200)
            else:
                elevation = abs(np.random.normal(200, 100))
            
            features["elevation"] = max(0, elevation)
            features["slope"] = abs(np.random.normal(5, 3))  # degrees
            
        except Exception as e:
            print(f"Error getting topographic features: {e}")
            features["elevation"] = 100.0
            features["slope"] = 2.0
        
        return features
    
    async def _get_landcover_features(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Get land cover features including impervious surface percentage
        """
        features = {}
        
        try:
            # Simplified land cover lookup - in production, use NLCD or similar
            # Higher impervious surface in urban areas (simplified urban detection)
            if self._is_urban_area(lat, lon):
                impervious_pct = np.random.uniform(30, 80)
                forest_pct = np.random.uniform(0, 20)
                water_pct = np.random.uniform(0, 10)
            else:
                impervious_pct = np.random.uniform(0, 15)
                forest_pct = np.random.uniform(20, 70)
                water_pct = np.random.uniform(0, 30)
            
            features["impervious_pct"] = impervious_pct
            features["forest_pct"] = forest_pct
            features["water_pct"] = water_pct
            features["urban_density"] = impervious_pct / 100.0
            
        except Exception as e:
            print(f"Error getting land cover features: {e}")
            features["impervious_pct"] = 10.0
            features["forest_pct"] = 40.0
            features["water_pct"] = 5.0
            features["urban_density"] = 0.1
        
        return features
    
    def _is_urban_area(self, lat: float, lon: float) -> bool:
        """
        Simple urban area detection based on major city coordinates
        """
        major_cities = [
            (40.7128, -74.0060),  # NYC
            (34.0522, -118.2437), # LA
            (41.8781, -87.6298),  # Chicago
            (29.7604, -95.3698),  # Houston
            (39.9526, -75.1652),  # Philadelphia
            (33.4484, -112.0740), # Phoenix
            (32.7767, -96.7970),  # Dallas
            (37.7749, -122.4194), # San Francisco
        ]
        
        for city_lat, city_lon in major_cities:
            distance = np.sqrt((lat - city_lat)**2 + (lon - city_lon)**2)
            if distance < 1.0:  # Within ~100km
                return True
        return False 