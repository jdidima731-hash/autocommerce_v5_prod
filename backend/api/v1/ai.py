"""api/v1/ai.py — AI utility endpoints (vision test, product search)"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from middleware.tenant import current_tenant_id
from models.database import get_db
from services.vision_analyzer import analyze_image_bytes, analyze_image_url
from services.embedding_search import find_best_match, search_products

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ai", tags=["AI"])


# ─── Test vision with uploaded image ─────────────────────────────────────────
@router.post("/vision/upload")
async def test_vision_upload(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload an image and test the full vision → product match pipeline."""
    store_id = current_tenant_id.get()

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    image_bytes = await file.read()
    if len(image_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large (max 5 MB)")

    # Vision analysis
    vision = await analyze_image_bytes(image_bytes)

    # Product match
    match = await find_best_match(db, store_id, vision)

    return {
        "vision_analysis": vision,
        "stock_match": match,
    }


# ─── Test vision with URL ─────────────────────────────────────────────────────
class VisionUrlRequest(BaseModel):
    image_url: str
    search_stock: bool = True


@router.post("/vision/url")
async def test_vision_url(
    body: VisionUrlRequest,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    vision = await analyze_image_url(body.image_url)

    result = {"vision_analysis": vision}
    if body.search_stock:
        result["stock_match"] = await find_best_match(db, store_id, vision)

    return result


# ─── Semantic product search ──────────────────────────────────────────────────
class SemanticSearchRequest(BaseModel):
    query: str
    top_k: int = 5


@router.post("/search")
async def semantic_search(
    body: SemanticSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    store_id = current_tenant_id.get()
    vision_like = {
        "type": body.query,
        "color": "",
        "brand": None,
        "keywords": body.query.split(),
    }
    results = await search_products(db, store_id, vision_like, top_k=body.top_k)
    return {"query": body.query, "results": results, "count": len(results)}
