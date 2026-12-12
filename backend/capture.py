import os
import re
import secrets
import cloudinary
import cloudinary.uploader
from datetime import datetime
from typing import Optional, Dict
import io
from urllib.parse import urlparse

# Cloudinary Configuration (must come from environment variables; no hardcoded secrets)
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET")
)

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}


def sanitize_path_segment(value: str) -> str:
    """Restrict folder/ID path segments to safe alphanumeric, underscore, and hyphen characters."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", (value or "").strip())
    return cleaned or "unknown"

def upload_to_cloudinary(image_data: bytes, folder: str, filename: str) -> Optional[Dict]:
    """
    Upload image to Cloudinary
    
    Args:
        image_data: Image bytes
        folder: Folder structure (e.g., "enrollmentNumber_branch_year_section")
        filename: Base filename without extension
        
    Returns:
        Dictionary with upload result including URL
    """
    try:
        # Upload to Cloudinary
        result = cloudinary.uploader.upload(
            image_data,
            folder=f"face_recognition/{folder}",
            public_id=filename,
            resource_type="image",
            overwrite=True
        )
        
        return {
            "url": result.get("secure_url"),
            "public_id": result.get("public_id"),
            "folder": folder,
            "filename": filename
        }
        
    except Exception as e:
        print(f"Error uploading to Cloudinary: {e}")
        return None

def download_from_cloudinary(public_id: str) -> Optional[bytes]:
    """
    Download image from Cloudinary using public_id
    
    Args:
        public_id: Cloudinary public ID
        
    Returns:
        Image bytes
    """
    try:
        import requests
        
        # Get the URL from Cloudinary
        url = cloudinary.CloudinaryImage(public_id).build_url()
        
        # Download the image with explicit timeout
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            return response.content
        return None
        
    except Exception as e:
        print(f"Error downloading from Cloudinary: {e}")
        return None

def download_from_url(url: str) -> Optional[bytes]:
    """Download image from an allowlisted HTTPS URL with size bounds."""
    try:
        import requests

        parsed = urlparse(url or "")
        if parsed.scheme != "https" or not parsed.netloc:
            return None

        response = requests.get(url, timeout=10, stream=True)
        if response.status_code != 200:
            return None

        chunks = []
        total = 0
        for chunk in response.iter_content(chunk_size=65536):
            total += len(chunk)
            if total > MAX_IMAGE_BYTES * 2:
                return None
            chunks.append(chunk)
        return b"".join(chunks)

    except Exception as e:
        print(f"Error downloading from URL: {e}")
        return None


def generate_guest_token() -> str:
    """Generate cryptographically random guest token in format: guest_YYYYMMDD_<hex>."""
    date_str = datetime.now().strftime("%Y%m%d")
    return f"guest_{date_str}_{secrets.token_hex(6)}"


def validate_image(image_data: bytes) -> bool:
    """Validate uploaded bytes size and actual image format (JPEG/PNG/WEBP)."""
    if not image_data or len(image_data) > MAX_IMAGE_BYTES:
        return False
    try:
        from PIL import Image

        Image.MAX_IMAGE_PIXELS = 25_000_000
        img = Image.open(io.BytesIO(image_data))
        fmt = (img.format or "").upper()
        width, height = img.size
        if width * height > 25_000_000:
            return False
        img.verify()
        return fmt in ALLOWED_IMAGE_FORMATS

    except Exception:
        return False

def resize_image(image_data: bytes, max_width: int = 800, max_height: int = 800) -> bytes:
    """
    Resize image to reduce storage size
    
    Args:
        image_data: Original image bytes
        max_width: Maximum width
        max_height: Maximum height
        
    Returns:
        Resized image bytes
    """
    try:
        from PIL import Image
        
        # Open image
        img = Image.open(io.BytesIO(image_data))
        
        # Calculate new size maintaining aspect ratio
        img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
        
        # Save to bytes
        output = io.BytesIO()
        img.save(output, format='JPEG', quality=85)
        output.seek(0)
        
        return output.read()
        
    except Exception as e:
        print(f"Error resizing image: {e}")
        return image_data

def delete_from_cloudinary(public_id: str) -> bool:
    """
    Delete image from Cloudinary
    
    Args:
        public_id: Cloudinary public ID
        
    Returns:
        True if deleted successfully, False otherwise
    """
    try:
        result = cloudinary.uploader.destroy(public_id)
        
        return result.get("result") == "ok"
        
    except Exception as e:
        print(f"Error deleting from Cloudinary: {e}")
        return False

def create_folder_name(enrollment_number: str, branch: str, year: str, section: str) -> str:
    """
    Create standardized folder name
    
    Args:
        enrollment_number: Student enrollment number
        branch: Branch/Department (e.g., CS, IT)
        year: Academic year/semester
        section: Section name
        
    Returns:
        Folder name string
    """
    return f"{enrollment_number}_{branch}_{year}_{section}"

def get_cloudinary_folder_url(folder: str) -> str:
    """
    Get Cloudinary folder URL
    
    Args:
        folder: Folder name
        
    Returns:
        Cloudinary folder URL
    """
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "YOUR_CLOUD_NAME")
    return f"https://res.cloudinary.com/{cloud_name}/image/upload/face_recognition/{folder}/"