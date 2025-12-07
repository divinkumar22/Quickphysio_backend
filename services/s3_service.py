"""
S3 Service - Handle AWS S3 file uploads for call recordings
"""
import boto3
import os
from botocore.exceptions import ClientError
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

# AWS Configuration
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
AWS_S3_BUCKET_NAME = os.getenv("AWS_S3_BUCKET_NAME")

# Initialize S3 client
s3_client = None

if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY:
    try:
        s3_client = boto3.client(
            's3',
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
            region_name=AWS_REGION
        )
        print("✅ S3 client initialized successfully")
    except Exception as e:
        print(f"⚠️ S3 client initialization error: {e}")
else:
    print("⚠️ AWS credentials not found. S3 uploads will fail.")


def upload_call_recording(file_path: str, session_id: str) -> Optional[str]:
    """
    Upload call recording file to S3
    
    Args:
        file_path: Local path to the audio file
        session_id: Unique session ID for the recording
        
    Returns:
        S3 URL of the uploaded file, or None if upload fails
    """
    if not s3_client:
        print("❌ S3 client not initialized. Check AWS credentials.")
        return None
    
    if not AWS_S3_BUCKET_NAME:
        print("❌ AWS_S3_BUCKET_NAME not configured.")
        return None
    
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        return None
    
    try:
        # Generate S3 key (path in bucket)
        file_extension = Path(file_path).suffix or '.mp3'
        s3_key = f"call_recordings/{session_id}{file_extension}"
        
        # Upload file to S3
        s3_client.upload_file(
            file_path,
            AWS_S3_BUCKET_NAME,
            s3_key,
            ExtraArgs={
                'ContentType': 'audio/mpeg',
                'ACL': 'private'  # Private access - only authenticated users can access
            }
        )
        
        # Generate S3 URL
        s3_url = f"https://{AWS_S3_BUCKET_NAME}.s3.{AWS_REGION}.amazonaws.com/{s3_key}"
        
        print(f"✅ Call recording uploaded to S3: {s3_url}")
        return s3_url
        
    except ClientError as e:
        print(f"❌ S3 upload error: {e}")
        return None
    except Exception as e:
        print(f"❌ Unexpected error during S3 upload: {e}")
        return None


def generate_presigned_url(s3_key: str, expiration: int = 3600) -> Optional[str]:
    """
    Generate a presigned URL for temporary access to a private S3 object
    
    Args:
        s3_key: S3 object key (path in bucket)
        expiration: URL expiration time in seconds (default: 1 hour)
        
    Returns:
        Presigned URL or None if generation fails
    """
    if not s3_client:
        return None
    
    try:
        url = s3_client.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': AWS_S3_BUCKET_NAME,
                'Key': s3_key
            },
            ExpiresIn=expiration
        )
        return url
    except ClientError as e:
        print(f"❌ Error generating presigned URL: {e}")
        return None

