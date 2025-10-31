import os
import boto3
from botocore.config import Config
from botocore.exceptions import NoCredentialsError


def get_s3_client():
    """
    Get configured S3 client
    """
    try:
        # Use environment variables or default to local MinIO
        aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
        aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
        endpoint_url = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
        region_name = os.getenv("AWS_REGION", "us-east-1")
        
        # Configure S3 client
        config = Config(
            region_name=region_name,
            retries={'max_attempts': 3},
            max_pool_connections=50
        )
        
        s3_client = boto3.client(
            's3',
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
            endpoint_url=endpoint_url,
            config=config
        )
        
        return s3_client
        
    except NoCredentialsError:
        print("AWS credentials not found. Using default configuration.")
        return boto3.client('s3')
    except Exception as e:
        print(f"Error initializing S3 client: {e}")
        return None


def ensure_bucket_exists(bucket_name: str):
    """
    Ensure S3 bucket exists, create if it doesn't
    """
    s3_client = get_s3_client()
    if not s3_client:
        return False
        
    try:
        s3_client.head_bucket(Bucket=bucket_name)
        return True
    except:
        try:
            s3_client.create_bucket(Bucket=bucket_name)
            print(f"Created bucket: {bucket_name}")
            return True
        except Exception as e:
            print(f"Error creating bucket {bucket_name}: {e}")
            return False 