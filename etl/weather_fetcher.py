"""
Weather data fetcher for ERA5-Land and NOAA GFS data
"""

import os
import logging
from datetime import datetime, timedelta, date
from typing import Optional, Dict, Any
import tempfile
from pathlib import Path

import cdsapi
import requests
import xarray as xr
import numpy as np
import pandas as pd
from retrying import retry

logger = logging.getLogger(__name__)


class WeatherFetcher:
    """Fetches weather data from various sources"""
    
    def __init__(self):
        self.cds_client = self._init_cds_client()
        self.conus_bounds = {
            'north': 49.0,
            'west': -125.0,
            'south': 24.0,
            'east': -66.0
        }
    
    def _init_cds_client(self) -> Optional[cdsapi.Client]:
        """Initialize CDS API client"""
        try:
            # CDS API credentials should be in ~/.cdsapirc or environment
            return cdsapi.Client()
        except Exception as e:
            logger.warning(f"Could not initialize CDS API client: {e}")
            return None
    
    @retry(stop_max_attempt_number=3, wait_fixed=5000)
    def fetch_era5_land(self, start_date: date, end_date: date) -> Optional[xr.Dataset]:
        """
        Fetch ERA5-Land data for CONUS region
        """
        if not self.cds_client:
            logger.error("CDS API client not available")
            return None
        
        try:
            logger.info(f"Fetching ERA5-Land data from {start_date} to {end_date}")
            
            # Create temporary file for download
            with tempfile.NamedTemporaryFile(suffix='.nc', delete=False) as tmp_file:
                tmp_path = tmp_file.name
            
            # ERA5-Land request parameters
            request_params = {
                'variable': [
                    'total_precipitation',
                    '2m_temperature',
                    'surface_pressure',
                    'volumetric_soil_water_layer_1',
                    '10m_u_component_of_wind',
                    '10m_v_component_of_wind'
                ],
                'year': [str(year) for year in range(start_date.year, end_date.year + 1)],
                'month': [f"{month:02d}" for month in self._get_months_in_range(start_date, end_date)],
                'day': [f"{day:02d}" for day in range(1, 32)],  # API will filter valid days
                'time': [
                    '00:00', '01:00', '02:00', '03:00', '04:00', '05:00',
                    '06:00', '07:00', '08:00', '09:00', '10:00', '11:00',
                    '12:00', '13:00', '14:00', '15:00', '16:00', '17:00',
                    '18:00', '19:00', '20:00', '21:00', '22:00', '23:00'
                ],
                'area': [
                    self.conus_bounds['north'],
                    self.conus_bounds['west'],
                    self.conus_bounds['south'],
                    self.conus_bounds['east']
                ],
                'format': 'netcdf'
            }
            
            # Submit request to CDS
            self.cds_client.retrieve(
                'reanalysis-era5-land',
                request_params,
                tmp_path
            )
            
            # Load the downloaded file
            dataset = xr.open_dataset(tmp_path)
            
            # Filter by actual date range
            dataset = dataset.sel(
                time=slice(
                    start_date.strftime('%Y-%m-%d'),
                    end_date.strftime('%Y-%m-%d')
                )
            )
            
            # Clean up temporary file
            os.unlink(tmp_path)
            
            logger.info(f"Successfully fetched ERA5-Land data: {dataset.dims}")
            return dataset
            
        except Exception as e:
            logger.error(f"Error fetching ERA5-Land data: {e}")
            if 'tmp_path' in locals() and os.path.exists(tmp_path):
                os.unlink(tmp_path)
            return None
    
    @retry(stop_max_attempt_number=3, wait_fixed=2000)
    def fetch_gfs_forecast(self) -> Optional[xr.Dataset]:
        """
        Fetch NOAA GFS 7-day forecast data
        """
        try:
            # GFS forecast is available at multiple forecast hours
            # We'll fetch the latest 00Z run for 7-day forecast
            
            base_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            if datetime.utcnow().hour < 6:  # If before 06Z, use previous day
                base_time -= timedelta(days=1)
            
            logger.info(f"Fetching GFS forecast data from {base_time}")
            
            # NOAA GFS data URLs (simplified - in production use proper NOMADS URLs)
            datasets = []
            
            for forecast_hour in range(0, 169, 3):  # 0 to 168 hours, every 3 hours
                gfs_url = self._build_gfs_url(base_time, forecast_hour)
                
                try:
                    # Download GFS GRIB2 file
                    response = requests.get(gfs_url, timeout=30)
                    response.raise_for_status()
                    
                    # Save to temporary file and open with xarray
                    with tempfile.NamedTemporaryFile(suffix='.grib2', delete=False) as tmp_file:
                        tmp_file.write(response.content)
                        tmp_path = tmp_file.name
                    
                    # Open GRIB file (requires cfgrib backend)
                    try:
                        ds = xr.open_dataset(tmp_path, engine='cfgrib')
                        
                        # Filter to CONUS region
                        ds = ds.sel(
                            latitude=slice(self.conus_bounds['north'], self.conus_bounds['south']),
                            longitude=slice(self.conus_bounds['west'], self.conus_bounds['east'])
                        )
                        
                        datasets.append(ds)
                        
                    except Exception as e:
                        logger.warning(f"Could not process GFS file for hour {forecast_hour}: {e}")
                    finally:
                        os.unlink(tmp_path)
                        
                except requests.RequestException as e:
                    logger.warning(f"Could not download GFS data for hour {forecast_hour}: {e}")
                    continue
            
            if datasets:
                # Combine all forecast hours
                combined_dataset = xr.concat(datasets, dim='time')
                logger.info(f"Successfully fetched GFS forecast data: {combined_dataset.dims}")
                return combined_dataset
            else:
                logger.warning("No GFS forecast data retrieved")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching GFS forecast data: {e}")
            return None
    
    def _get_months_in_range(self, start_date: date, end_date: date) -> list:
        """Get list of months in date range"""
        months = set()
        current = start_date
        while current <= end_date:
            months.add(current.month)
            if current.month == 12:
                current = current.replace(year=current.year + 1, month=1)
            else:
                current = current.replace(month=current.month + 1)
        return sorted(list(months))
    
    def _build_gfs_url(self, base_time: datetime, forecast_hour: int) -> str:
        """
        Build GFS data URL for specific forecast hour
        Note: This is a simplified URL - production should use NOMADS
        """
        date_str = base_time.strftime('%Y%m%d')
        hour_str = base_time.strftime('%H')
        
        # Simplified GFS URL structure
        base_url = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs/prod"
        filename = f"gfs.t{hour_str}z.pgrb2.0p25.f{forecast_hour:03d}"
        
        return f"{base_url}/gfs.{date_str}/{hour_str}/{filename}"
    
    def create_mock_data(self, start_date: date, end_date: date) -> xr.Dataset:
        """
        Create mock weather data for testing when APIs are unavailable
        """
        logger.info("Creating mock weather data for testing")
        
        # Create coordinate arrays
        times = pd.date_range(start_date, end_date, freq='D')
        lats = np.arange(self.conus_bounds['south'], self.conus_bounds['north'], 0.25)
        lons = np.arange(self.conus_bounds['west'], self.conus_bounds['east'], 0.25)
        
        # Create mock data arrays
        np.random.seed(42)  # For reproducible mock data
        
        data_vars = {
            'total_precipitation': (['time', 'latitude', 'longitude'], 
                                  np.random.exponential(2, (len(times), len(lats), len(lons)))),
            '2m_temperature': (['time', 'latitude', 'longitude'],
                              np.random.normal(288, 15, (len(times), len(lats), len(lons)))),
            'surface_pressure': (['time', 'latitude', 'longitude'],
                               np.random.normal(101325, 5000, (len(times), len(lats), len(lons)))),
        }
        
        coords = {
            'time': times,
            'latitude': lats,
            'longitude': lons
        }
        
        return xr.Dataset(data_vars, coords) 