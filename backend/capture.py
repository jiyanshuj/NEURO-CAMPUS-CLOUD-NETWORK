import ipaddress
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
        print(f"Error uploading to Cloudinary: {type(e).__name__}")
        return None


def _is_safe_public_hostname(hostname: str) -> bool:
    """Reject localhost, internal hostnames, and private/loopback/link-local IP literals."""
    if not hostname:
        return False
    lower = hostname.strip().lower().rstrip(".")
    if lower in ("localhost",) or lower.endswith((".local", ".internal", ".localhost")):
        return False
    try:
        ip = ipaddress.ip_address(lower)
        return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified)
    except ValueError:
        return True


def download_from_url(url: str) -> Optional[bytes]:
    """Download image from an allowlisted public HTTPS URL with size bounds."""
    try:
        import requests

        parsed = urlparse(url or "")
        if parsed.scheme != "https" or not parsed.netloc or not _is_safe_public_hostname(parsed.hostname or ""):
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
        print(f"Error downloading from URL: {type(e).__name__}")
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