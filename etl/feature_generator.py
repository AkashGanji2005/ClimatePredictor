"""
Feature generator for processing raw weather data into ML features
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

import pandas as pd
import numpy as np
import xarray as xr

logger = logging.getLogger(__name__)


class FeatureGenerator:
    """Generates ML features from raw weather data"""
    
    def __init__(self):
        self.feature_config = {
            'precipitation_rolling_windows': [1, 3, 7, 14, 30],
            'temperature_rolling_windows': [1, 3, 7, 14],
            'pressure_rolling_windows': [1, 3, 7],
        }
    
    def process_era5_data(self, era5_dataset: xr.Dataset) -> pd.DataFrame:
        """
        Process ERA5-Land dataset into feature dataframe
        """
        logger.info("Processing ERA5-Land data into features")
        
        try:
            # Convert to pandas DataFrame for easier processing
            df_list = []
            
            for time_idx, time_val in enumerate(era5_dataset.time.values):
                for lat_idx, lat_val in enumerate(era5_dataset.latitude.values):
                    for lon_idx, lon_val in enumerate(era5_dataset.longitude.values):
                        
                        # Extract values for this grid point
                        row = {
                            'time': pd.to_datetime(time_val),
                            'lat': float(lat_val),
                            'lon': float(lon_val),
                        }
                        
                        # Extract weather variables
                        if 'total_precipitation' in era5_dataset.data_vars:
                            row['precipitation'] = float(
                                era5_dataset.total_precipitation.isel(
                                    time=time_idx, latitude=lat_idx, longitude=lon_idx
                                ).values
                            )
                        
                        if '2m_temperature' in era5_dataset.data_vars:
                            row['temperature'] = float(
                                era5_dataset['2m_temperature'].isel(
                                    time=time_idx, latitude=lat_idx, longitude=lon_idx
                                ).values
                            ) - 273.15  # Convert K to C
                        
                        if 'surface_pressure' in era5_dataset.data_vars:
                            row['pressure'] = float(
                                era5_dataset.surface_pressure.isel(
                                    time=time_idx, latitude=lat_idx, longitude=lon_idx
                                ).values
                            ) / 100  # Convert Pa to hPa
                        
                        if 'volumetric_soil_water_layer_1' in era5_dataset.data_vars:
                            row['soil_moisture'] = float(
                                era5_dataset.volumetric_soil_water_layer_1.isel(
                                    time=time_idx, latitude=lat_idx, longitude=lon_idx
                                ).values
                            )
                        
                        # Wind components
                        if '10m_u_component_of_wind' in era5_dataset.data_vars:
                            u_wind = float(
                                era5_dataset['10m_u_component_of_wind'].isel(
                                    time=time_idx, latitude=lat_idx, longitude=lon_idx
                                ).values
                            )
                            v_wind = float(
                                era5_dataset['10m_v_component_of_wind'].isel(
                                    time=time_idx, latitude=lat_idx, longitude=lon_idx
                                ).values
                            )
                            row['wind_speed'] = np.sqrt(u_wind**2 + v_wind**2)
                            row['wind_direction'] = np.arctan2(v_wind, u_wind) * 180 / np.pi
                        
                        df_list.append(row)
            
            df = pd.DataFrame(df_list)
            
            # Generate derived features
            df = self._generate_precipitation_features(df)
            df = self._generate_temperature_features(df)
            df = self._generate_temporal_features(df)
            
            logger.info(f"Generated features dataframe with shape: {df.shape}")
            return df
            
        except Exception as e:
            logger.error(f"Error processing ERA5 data: {e}")
            raise
    
    def process_gfs_data(self, gfs_dataset: xr.Dataset) -> pd.DataFrame:
        """
        Process GFS forecast dataset into feature dataframe
        """
        logger.info("Processing GFS forecast data into features")
        
        try:
            # Similar processing to ERA5 but for forecast data
            df_list = []
            
            for time_idx, time_val in enumerate(gfs_dataset.time.values):
                for lat_idx, lat_val in enumerate(gfs_dataset.latitude.values):
                    for lon_idx, lon_val in enumerate(gfs_dataset.longitude.values):
                        
                        row = {
                            'time': pd.to_datetime(time_val),
                            'lat': float(lat_val),
                            'lon': float(lon_val),
                            'forecast_hour': time_idx * 3,  # Assuming 3-hourly data
                        }
                        
                        # Extract forecast variables (names may differ from ERA5)
                        for var in gfs_dataset.data_vars:
                            try:
                                value = float(
                                    gfs_dataset[var].isel(
                                        time=time_idx, latitude=lat_idx, longitude=lon_idx
                                    ).values
                                )
                                row[f'forecast_{var}'] = value
                            except:
                                continue
                        
                        df_list.append(row)
            
            df = pd.DataFrame(df_list)
            
            # Generate forecast-specific features
            df = self._generate_forecast_features(df)
            
            logger.info(f"Generated forecast features dataframe with shape: {df.shape}")
            return df
            
        except Exception as e:
            logger.error(f"Error processing GFS data: {e}")
            raise
    
    def _generate_precipitation_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate precipitation-based features"""
        logger.debug("Generating precipitation features")
        
        if 'precipitation' not in df.columns:
            return df
        
        # Sort by location and time for rolling calculations
        df = df.sort_values(['lat', 'lon', 'time'])
        
        # Rolling precipitation features
        for window in self.feature_config['precipitation_rolling_windows']:
            df[f'precip_{window}day_sum'] = df.groupby(['lat', 'lon'])['precipitation'].rolling(
                window=window * 24, min_periods=1  # Assuming hourly data
            ).sum().reset_index(0, drop=True)
            
            df[f'precip_{window}day_max'] = df.groupby(['lat', 'lon'])['precipitation'].rolling(
                window=window * 24, min_periods=1
            ).max().reset_index(0, drop=True)
            
            df[f'precip_{window}day_mean'] = df.groupby(['lat', 'lon'])['precipitation'].rolling(
                window=window * 24, min_periods=1
            ).mean().reset_index(0, drop=True)
        
        # Precipitation intensity categories
        df['precip_intensity'] = pd.cut(
            df['precipitation'],
            bins=[0, 0.1, 2.5, 10, 50, np.inf],
            labels=['none', 'light', 'moderate', 'heavy', 'extreme']
        )
        
        # Days since last significant precipitation
        df['precip_significant'] = (df['precipitation'] > 5.0).astype(int)
        df['days_since_significant_precip'] = df.groupby(['lat', 'lon']).apply(
            lambda x: (x['time'] - x[x['precip_significant'] == 1]['time'].max()).dt.days
        ).reset_index(0, drop=True)
        
        return df
    
    def _generate_temperature_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate temperature-based features"""
        logger.debug("Generating temperature features")
        
        if 'temperature' not in df.columns:
            return df
        
        # Sort by location and time
        df = df.sort_values(['lat', 'lon', 'time'])
        
        # Rolling temperature features
        for window in self.feature_config['temperature_rolling_windows']:
            df[f'temp_{window}day_mean'] = df.groupby(['lat', 'lon'])['temperature'].rolling(
                window=window * 24, min_periods=1
            ).mean().reset_index(0, drop=True)
            
            df[f'temp_{window}day_max'] = df.groupby(['lat', 'lon'])['temperature'].rolling(
                window=window * 24, min_periods=1
            ).max().reset_index(0, drop=True)
            
            df[f'temp_{window}day_min'] = df.groupby(['lat', 'lon'])['temperature'].rolling(
                window=window * 24, min_periods=1
            ).min().reset_index(0, drop=True)
        
        # Temperature anomalies (vs 30-day mean)
        df['temp_30day_baseline'] = df.groupby(['lat', 'lon'])['temperature'].rolling(
            window=30 * 24, min_periods=24 * 7  # At least 7 days
        ).mean().reset_index(0, drop=True)
        
        df['temp_anomaly'] = df['temperature'] - df['temp_30day_baseline']
        
        # Heat/cold stress indicators
        df['heat_stress_days'] = (df['temp_7day_max'] > 35).astype(int)  # Above 35°C
        df['cold_stress_days'] = (df['temp_7day_min'] < -10).astype(int)  # Below -10°C
        
        # Growing degree days
        df['gdd'] = np.maximum(0, (df['temp_1day_max'] + df['temp_1day_min']) / 2 - 10)
        
        return df
    
    def _generate_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate time-based features"""
        logger.debug("Generating temporal features")
        
        df['year'] = df['time'].dt.year
        df['month'] = df['time'].dt.month
        df['day'] = df['time'].dt.day
        df['hour'] = df['time'].dt.hour
        df['day_of_year'] = df['time'].dt.dayofyear
        df['week_of_year'] = df['time'].dt.isocalendar().week
        
        # Seasonal indicators
        df['season'] = df['month'].map({
            12: 'winter', 1: 'winter', 2: 'winter',
            3: 'spring', 4: 'spring', 5: 'spring',
            6: 'summer', 7: 'summer', 8: 'summer',
            9: 'fall', 10: 'fall', 11: 'fall'
        })
        
        # Cyclical encoding for temporal features
        df['month_sin'] = np.sin(2 * np.pi * df['month'] / 12)
        df['month_cos'] = np.cos(2 * np.pi * df['month'] / 12)
        df['hour_sin'] = np.sin(2 * np.pi * df['hour'] / 24)
        df['hour_cos'] = np.cos(2 * np.pi * df['hour'] / 24)
        
        return df
    
    def _generate_forecast_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate forecast-specific features"""
        logger.debug("Generating forecast features")
        
        # Forecast lead time features
        df['forecast_day'] = df['forecast_hour'] // 24
        df['forecast_period'] = pd.cut(
            df['forecast_hour'],
            bins=[0, 24, 72, 168, np.inf],
            labels=['short', 'medium', 'extended', 'long']
        )
        
        # Forecast uncertainty indicators (simplified)
        df['forecast_confidence'] = np.maximum(0, 1 - df['forecast_hour'] / 168)
        
        return df
    
    def generate_training_features(self, historical_df: pd.DataFrame, 
                                 target_events: pd.DataFrame) -> pd.DataFrame:
        """
        Generate features specifically for model training
        """
        logger.info("Generating training features")
        
        try:
            # Merge with target events (flood/heat events)
            training_df = historical_df.merge(
                target_events,
                on=['lat', 'lon', 'time'],
                how='left'
            )
            
            # Fill missing targets with 0 (no event)
            training_df['flood_event'] = training_df.get('flood_event', 0).fillna(0)
            training_df['heat_event'] = training_df.get('heat_event', 0).fillna(0)
            
            # Add location-based features
            training_df = self._add_geographic_features(training_df)
            
            # Feature engineering for ML
            feature_columns = [col for col in training_df.columns 
                             if col not in ['time', 'lat', 'lon', 'flood_event', 'heat_event']]
            
            # Handle missing values
            for col in feature_columns:
                if training_df[col].dtype in ['float64', 'int64']:
                    training_df[col] = training_df[col].fillna(training_df[col].median())
                else:
                    training_df[col] = training_df[col].fillna('unknown')
            
            logger.info(f"Generated training features: {len(feature_columns)} features")
            return training_df
            
        except Exception as e:
            logger.error(f"Error generating training features: {e}")
            raise
    
    def _add_geographic_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add geography-based features"""
        
        # Distance to coast (simplified)
        df['dist_to_coast'] = np.minimum(
            np.abs(df['lon'] + 66),  # Atlantic
            np.minimum(
                np.abs(df['lon'] + 125),  # Pacific
                np.abs(df['lat'] - 24)  # Gulf
            )
        )
        
        # Elevation proxy (very simplified)
        df['elevation_proxy'] = np.where(
            (df['lon'] > -120) & (df['lon'] < -100) & (df['lat'] > 35) & (df['lat'] < 45),
            1500,  # Rocky Mountains
            np.where(
                (df['lon'] > -80) & (df['lon'] < -75) & (df['lat'] > 35) & (df['lat'] < 40),
                800,  # Appalachians
                100   # Otherwise low elevation
            )
        )
        
        # Climate zone (very simplified)
        df['climate_zone'] = 'temperate'  # Default
        df.loc[(df['lat'] < 30), 'climate_zone'] = 'subtropical'
        df.loc[(df['lat'] > 45), 'climate_zone'] = 'continental'
        df.loc[(df['lon'] < -100) & (df['lat'] > 35) & (df['lat'] < 45), 'climate_zone'] = 'mountain'
        
        return df 