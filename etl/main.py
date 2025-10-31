#!/usr/bin/env python3
"""
ClimaRisk ETL Pipeline
Fetches ERA5-Land and NOAA GFS data for CONUS region
"""

import os
import sys
import logging
import asyncio
from datetime import datetime, timedelta
from pathlib import Path

import schedule
import time
from retrying import retry

from weather_fetcher import WeatherFetcher
from feature_generator import FeatureGenerator
from s3_uploader import S3Uploader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('etl.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class ETLPipeline:
    """Main ETL Pipeline class"""
    
    def __init__(self):
        self.weather_fetcher = WeatherFetcher()
        self.feature_generator = FeatureGenerator()
        self.s3_uploader = S3Uploader()
        
    @retry(stop_max_attempt_number=3, wait_fixed=2000)
    async def run_daily_pipeline(self):
        """Run the daily ETL pipeline"""
        logger.info("Starting daily ETL pipeline")
        
        try:
            # Define date range (yesterday)
            end_date = datetime.now().date() - timedelta(days=1)
            start_date = end_date
            
            logger.info(f"Processing data for {start_date} to {end_date}")
            
            # Step 1: Fetch ERA5-Land data
            logger.info("Fetching ERA5-Land data...")
            era5_data = self.weather_fetcher.fetch_era5_land(start_date, end_date)
            
            # Step 2: Fetch NOAA GFS forecast data
            logger.info("Fetching NOAA GFS forecast data...")
            gfs_data = self.weather_fetcher.fetch_gfs_forecast()
            
            # Step 3: Process and store data
            logger.info("Processing and uploading data...")
            
            # Process ERA5 data
            if era5_data:
                processed_era5 = self.feature_generator.process_era5_data(era5_data)
                await self.s3_uploader.upload_to_s3(
                    processed_era5, 
                    f"weather/era5/{start_date.strftime('%Y/%m/%d')}/",
                    "era5_daily.parquet"
                )
            
            # Process GFS data
            if gfs_data:
                processed_gfs = self.feature_generator.process_gfs_data(gfs_data)
                await self.s3_uploader.upload_to_s3(
                    processed_gfs,
                    f"weather/gfs/{datetime.now().strftime('%Y/%m/%d')}/",
                    "gfs_forecast.parquet"
                )
            
            logger.info("Daily ETL pipeline completed successfully")
            
        except Exception as e:
            logger.error(f"ETL pipeline failed: {e}")
            raise
    
    @retry(stop_max_attempt_number=3, wait_fixed=2000)
    async def run_historical_backfill(self, start_date: str, end_date: str):
        """Run historical data backfill"""
        logger.info(f"Starting historical backfill from {start_date} to {end_date}")
        
        try:
            from datetime import datetime
            start = datetime.strptime(start_date, '%Y-%m-%d').date()
            end = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            # Process in monthly chunks to avoid API limits
            current_date = start
            while current_date <= end:
                month_end = min(
                    current_date.replace(day=28) + timedelta(days=4),
                    end
                ).replace(day=1) - timedelta(days=1)
                
                logger.info(f"Processing {current_date} to {month_end}")
                
                # Fetch ERA5-Land data for the month
                era5_data = self.weather_fetcher.fetch_era5_land(current_date, month_end)
                
                if era5_data:
                    processed_data = self.feature_generator.process_era5_data(era5_data)
                    await self.s3_uploader.upload_to_s3(
                        processed_data,
                        f"weather/era5/{current_date.strftime('%Y/%m')}/",
                        "monthly_data.parquet"
                    )
                
                # Move to next month
                if current_date.month == 12:
                    current_date = current_date.replace(year=current_date.year + 1, month=1)
                else:
                    current_date = current_date.replace(month=current_date.month + 1)
                
                # Rate limiting
                time.sleep(5)
            
            logger.info("Historical backfill completed successfully")
            
        except Exception as e:
            logger.error(f"Historical backfill failed: {e}")
            raise
    
    def schedule_jobs(self):
        """Schedule ETL jobs"""
        # Run daily at 6 AM UTC
        schedule.every().day.at("06:00").do(self.run_daily_pipeline)
        
        logger.info("ETL jobs scheduled")
        
        # Keep the scheduler running
        while True:
            schedule.run_pending()
            time.sleep(60)


def main():
    """Main entry point"""
    pipeline = ETLPipeline()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "daily":
            asyncio.run(pipeline.run_daily_pipeline())
        elif command == "backfill" and len(sys.argv) == 4:
            start_date = sys.argv[2]
            end_date = sys.argv[3]
            asyncio.run(pipeline.run_historical_backfill(start_date, end_date))
        elif command == "schedule":
            pipeline.schedule_jobs()
        else:
            print("Usage:")
            print("  python main.py daily                    # Run daily pipeline once")
            print("  python main.py backfill YYYY-MM-DD YYYY-MM-DD  # Historical backfill")
            print("  python main.py schedule                 # Start scheduler")
    else:
        print("No command specified. Use 'daily', 'backfill', or 'schedule'")


if __name__ == "__main__":
    main() 