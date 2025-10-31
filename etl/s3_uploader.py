"""
S3 uploader for storing processed weather data
"""

import os
import logging
from io import BytesIO
from typing import Union, Optional
from pathlib import Path

import pandas as pd
import boto3
from botocore.exceptions import ClientError, NoCredentialsError

logger = logging.getLogger(__name__)


class S3Uploader:
    """Handles uploading processed data to S3"""
    
    def __init__(self):
        self.bucket_name = os.getenv("S3_BUCKET", "climarisk-data")
        self.s3_client = self._init_s3_client()
        self._ensure_bucket_exists()
    
    def _init_s3_client(self):
        """Initialize S3 client"""
        try:
            # Use environment variables or default to local MinIO
            aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
            aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
            endpoint_url = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
            region_name = os.getenv("AWS_REGION", "us-east-1")
            
            if endpoint_url:  # Local MinIO or custom S3 endpoint
                s3_client = boto3.client(
                    's3',
                    aws_access_key_id=aws_access_key_id,
                    aws_secret_access_key=aws_secret_access_key,
                    endpoint_url=endpoint_url,
                    region_name=region_name
                )
            else:  # AWS S3
                s3_client = boto3.client(
                    's3',
                    aws_access_key_id=aws_access_key_id,
                    aws_secret_access_key=aws_secret_access_key,
                    region_name=region_name
                )
            
            return s3_client
            
        except NoCredentialsError:
            logger.error("AWS credentials not found")
            return None
        except Exception as e:
            logger.error(f"Error initializing S3 client: {e}")
            return None
    
    def _ensure_bucket_exists(self):
        """Ensure S3 bucket exists"""
        if not self.s3_client:
            return False
            
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            return True
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                try:
                    self.s3_client.create_bucket(Bucket=self.bucket_name)
                    logger.info(f"Created S3 bucket: {self.bucket_name}")
                    return True
                except Exception as create_error:
                    logger.error(f"Error creating bucket {self.bucket_name}: {create_error}")
                    return False
            else:
                logger.error(f"Error checking bucket {self.bucket_name}: {e}")
                return False
    
    async def upload_to_s3(self, data: pd.DataFrame, s3_prefix: str, filename: str) -> bool:
        """
        Upload DataFrame to S3 as Parquet file
        
        Args:
            data: DataFrame to upload
            s3_prefix: S3 key prefix (directory structure)
            filename: Name of the file
            
        Returns:
            bool: Success status
        """
        if not self.s3_client:
            logger.error("S3 client not available")
            return False
        
        try:
            # Convert DataFrame to Parquet in memory
            buffer = BytesIO()
            data.to_parquet(buffer, engine='pyarrow', compression='snappy')
            buffer.seek(0)
            
            # Generate S3 key
            s3_key = f"{s3_prefix.rstrip('/')}/{filename}"
            
            logger.info(f"Uploading {len(data)} rows to s3://{self.bucket_name}/{s3_key}")
            
            # Upload to S3
            self.s3_client.upload_fileobj(
                buffer,
                self.bucket_name,
                s3_key,
                ExtraArgs={
                    'ContentType': 'application/octet-stream',
                    'Metadata': {
                        'rows': str(len(data)),
                        'columns': str(len(data.columns)),
                        'upload_time': pd.Timestamp.now().isoformat()
                    }
                }
            )
            
            logger.info(f"Successfully uploaded to s3://{self.bucket_name}/{s3_key}")
            return True
            
        except Exception as e:
            logger.error(f"Error uploading to S3: {e}")
            return False
    
    async def upload_file_to_s3(self, local_file_path: Union[str, Path], s3_key: str) -> bool:
        """
        Upload a local file to S3
        
        Args:
            local_file_path: Path to local file
            s3_key: S3 key for the uploaded file
            
        Returns:
            bool: Success status
        """
        if not self.s3_client:
            logger.error("S3 client not available")
            return False
        
        try:
            local_path = Path(local_file_path)
            if not local_path.exists():
                logger.error(f"Local file not found: {local_path}")
                return False
            
            logger.info(f"Uploading {local_path} to s3://{self.bucket_name}/{s3_key}")
            
            self.s3_client.upload_file(
                str(local_path),
                self.bucket_name,
                s3_key,
                ExtraArgs={
                    'Metadata': {
                        'upload_time': pd.Timestamp.now().isoformat(),
                        'original_filename': local_path.name
                    }
                }
            )
            
            logger.info(f"Successfully uploaded {local_path.name} to S3")
            return True
            
        except Exception as e:
            logger.error(f"Error uploading file to S3: {e}")
            return False
    
    def download_from_s3(self, s3_key: str, local_file_path: Optional[Union[str, Path]] = None) -> Optional[pd.DataFrame]:
        """
        Download Parquet file from S3 as DataFrame
        
        Args:
            s3_key: S3 key of the file to download
            local_file_path: Optional local path to save file
            
        Returns:
            DataFrame or None if error
        """
        if not self.s3_client:
            logger.error("S3 client not available")
            return None
        
        try:
            logger.info(f"Downloading s3://{self.bucket_name}/{s3_key}")
            
            if local_file_path:
                # Download to local file
                local_path = Path(local_file_path)
                local_path.parent.mkdir(parents=True, exist_ok=True)
                
                self.s3_client.download_file(
                    self.bucket_name,
                    s3_key,
                    str(local_path)
                )
                
                # Read from local file
                return pd.read_parquet(local_path)
            else:
                # Download to memory
                buffer = BytesIO()
                self.s3_client.download_fileobj(
                    self.bucket_name,
                    s3_key,
                    buffer
                )
                buffer.seek(0)
                
                return pd.read_parquet(buffer)
                
        except Exception as e:
            logger.error(f"Error downloading from S3: {e}")
            return None
    
    def list_s3_objects(self, prefix: str = "") -> list:
        """
        List objects in S3 bucket with given prefix
        
        Args:
            prefix: S3 key prefix to filter objects
            
        Returns:
            List of S3 object keys
        """
        if not self.s3_client:
            logger.error("S3 client not available")
            return []
        
        try:
            objects = []
            paginator = self.s3_client.get_paginator('list_objects_v2')
            
            for page in paginator.paginate(Bucket=self.bucket_name, Prefix=prefix):
                if 'Contents' in page:
                    for obj in page['Contents']:
                        objects.append(obj['Key'])
            
            logger.info(f"Found {len(objects)} objects with prefix '{prefix}'")
            return objects
            
        except Exception as e:
            logger.error(f"Error listing S3 objects: {e}")
            return []
    
    def delete_s3_object(self, s3_key: str) -> bool:
        """
        Delete object from S3
        
        Args:
            s3_key: S3 key of object to delete
            
        Returns:
            bool: Success status
        """
        if not self.s3_client:
            logger.error("S3 client not available")
            return False
        
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=s3_key)
            logger.info(f"Deleted s3://{self.bucket_name}/{s3_key}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting S3 object: {e}")
            return False
    
    def get_object_metadata(self, s3_key: str) -> Optional[dict]:
        """
        Get metadata for S3 object
        
        Args:
            s3_key: S3 key of object
            
        Returns:
            Dict with object metadata or None if error
        """
        if not self.s3_client:
            logger.error("S3 client not available")
            return None
        
        try:
            response = self.s3_client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return {
                'size': response.get('ContentLength', 0),
                'last_modified': response.get('LastModified'),
                'metadata': response.get('Metadata', {}),
                'content_type': response.get('ContentType', '')
            }
            
        except Exception as e:
            logger.error(f"Error getting S3 object metadata: {e}")
            return None 