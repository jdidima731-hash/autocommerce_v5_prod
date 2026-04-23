"""
vision_analyzer.py — GPT-4o Vision Pipeline
============================================
Analyses a product image and returns structured JSON describing:
  - product type, color, brand, material, condition
  - confidence score
  - suggested search keywords for stock matching
"""

import base64
import json
import logging
from io import BytesIO
from typing import Optional

import httpx
from openai import AsyncOpenAI
from PIL import Image

from config import settings

logger = logging.getLogger(__name__)

client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


# ─── Prompt ────────────────────────────────────────────────────────────────────
VISION_SYSTEM_PROMPT = """Tu es un expert en reconnaissance de produits commerciaux.
Analyse l'image et retourne UNIQUEMENT un objet JSON valide (sans backticks, sans texte avant/après).

Structure exacte attendue:
{
  "type": "catégorie principale (ex: t-shirt, chaussure, moteur, écran, sac)",
  "color": "couleur dominante en français",
  "brand": "marque détectée ou null",
  "material": "matière principale ou null",
  "condition": "neuf | occasion | usagé | indéterminé",
  "gender": "homme | femme | enfant | unisexe | null",
  "size_hint": "indice de taille si visible ou null",
  "keywords": ["mot1", "mot2", "mot3"],
  "confidence": 0.0,
  "description_fr": "description courte en français (1 phrase)",
  "description_ar": "وصف قصير بالعربية (جملة واحدة)"
}

Si l'image ne contient pas de produit commercial, retourne confidence: 0.0 et type: "non_produit"."""


async def download_whatsapp_media(media_id: str) -> bytes:
    """Download media bytes from WhatsApp Cloud API."""
    headers = {"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"}
    async with httpx.AsyncClient(timeout=30.0) as http:
        # Step 1: Get media URL
        r = await http.get(
            f"https://graph.facebook.com/v19.0/{media_id}",
            headers=headers,
        )
        r.raise_for_status()
        media_url = r.json()["url"]

        # Step 2: Download bytes
        r2 = await http.get(media_url, headers=headers)
        r2.raise_for_status()
        return r2.content


def _resize_image(image_bytes: bytes, max_size: int = 1024) -> str:
    """Resize image if too large and return base64 string."""
    try:
        img = Image.open(BytesIO(image_bytes))
        if max(img.size) > max_size:
            img.thumbnail((max_size, max_size), Image.LANCZOS)
        buffer = BytesIO()
        fmt = img.format or "JPEG"
        if fmt not in ("JPEG", "PNG", "WEBP", "GIF"):
            fmt = "JPEG"
        img.save(buffer, format=fmt)
        return base64.b64encode(buffer.getvalue()).decode("utf-8"), f"image/{fmt.lower()}"
    except Exception:
        return base64.b64encode(image_bytes).decode("utf-8"), "image/jpeg"


async def analyze_image_bytes(image_bytes: bytes) -> dict:
    """
    Send image bytes to GPT-4o Vision and return structured product dict.
    """
    b64, mime = _resize_image(image_bytes)

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_VISION_MODEL,
            max_tokens=600,
            messages=[
                {"role": "system", "content": VISION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime};base64,{b64}",
                                "detail": "high",
                            },
                        },
                        {"type": "text", "text": "Analyse ce produit."},
                    ],
                },
            ],
        )

        raw = response.choices[0].message.content.strip()
        # Strip accidental markdown fences
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
        result["raw_tokens"] = response.usage.total_tokens
        logger.info(f"Vision OK — type={result.get('type')} confidence={result.get('confidence')}")
        return result

    except json.JSONDecodeError as e:
        logger.error(f"Vision JSON parse error: {e} — raw: {raw[:300]}")
        return _fallback_result(f"JSON parse error: {e}")
    except Exception as e:
        logger.error(f"Vision API error: {e}")
        return _fallback_result(str(e))


async def analyze_whatsapp_image(media_id: str) -> dict:
    """Full pipeline: download from WhatsApp → analyse → return structured dict."""
    image_bytes = await download_whatsapp_media(media_id)
    return await analyze_image_bytes(image_bytes)


async def analyze_image_url(url: str) -> dict:
    """Analyse an image from a public URL (for testing / admin upload)."""
    async with httpx.AsyncClient(timeout=30.0) as http:
        r = await http.get(url)
        r.raise_for_status()
        return await analyze_image_bytes(r.content)


def _fallback_result(error: str) -> dict:
    return {
        "type": "unknown",
        "color": None,
        "brand": None,
        "material": None,
        "condition": "indéterminé",
        "gender": None,
        "size_hint": None,
        "keywords": [],
        "confidence": 0.0,
        "description_fr": "Analyse impossible",
        "description_ar": "تعذر التحليل",
        "error": error,
    }
