"""
image_parser.py — Image validation and preprocessing utilities
"""

import base64
import imghdr
import logging
from io import BytesIO
from typing import Tuple

from PIL import Image

logger = logging.getLogger(__name__)

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DIMENSION = 2048


def validate_image(data: bytes) -> Tuple[bool, str]:
    """Returns (is_valid, error_message)."""
    if len(data) > MAX_SIZE_BYTES:
        return False, f"Image too large ({len(data) // 1024} KB). Max 5 MB."

    img_type = imghdr.what(None, h=data)
    if img_type not in ("jpeg", "png", "webp", "gif"):
        return False, f"Unsupported image type: {img_type}"

    return True, ""


def resize_for_vision(image_bytes: bytes, max_dim: int = MAX_DIMENSION) -> Tuple[bytes, str]:
    """Resize image to fit within max_dim x max_dim. Returns (bytes, mime_type)."""
    try:
        img = Image.open(BytesIO(image_bytes))
        original_format = img.format or "JPEG"

        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.LANCZOS)
            logger.debug(f"Image resized to {img.size}")

        # Convert RGBA → RGB for JPEG
        if img.mode in ("RGBA", "P") and original_format == "JPEG":
            img = img.convert("RGB")

        output = BytesIO()
        save_format = original_format if original_format in ("JPEG", "PNG", "WEBP") else "JPEG"
        img.save(output, format=save_format, quality=85)
        mime = f"image/{save_format.lower()}"
        return output.getvalue(), mime

    except Exception as e:
        logger.error(f"Image resize error: {e}")
        return image_bytes, "image/jpeg"


def to_base64(image_bytes: bytes) -> str:
    return base64.b64encode(image_bytes).decode("utf-8")


def get_image_info(image_bytes: bytes) -> dict:
    """Returns basic image metadata."""
    try:
        img = Image.open(BytesIO(image_bytes))
        return {
            "width": img.size[0],
            "height": img.size[1],
            "format": img.format,
            "mode": img.mode,
            "size_kb": len(image_bytes) // 1024,
        }
    except Exception:
        return {"size_kb": len(image_bytes) // 1024}
