"""
embedding_search.py — Hybrid Product Search
============================================
Combines:
  1. Keyword/tag matching (fast, exact)
  2. OpenAI text-embedding cosine similarity (semantic)

Used to match a vision_analyzer result against the store's product catalog.
"""

import json
import logging
import math
from typing import Optional

import redis.asyncio as aioredis
from openai import AsyncOpenAI
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.database import Product

logger = logging.getLogger(__name__)

client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
# SaaS Fix: Lazy initialization for Redis to avoid event loop issues at import time
_redis_client = None

def get_redis():
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_CACHE_TTL = 86400  # 24h


# ─── Cosine similarity ────────────────────────────────────────────────────────
def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x ** 2 for x in a))
    norm_b = math.sqrt(sum(x ** 2 for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# ─── Get embedding (with Redis cache) ─────────────────────────────────────────
async def get_embedding(text: str) -> list[float]:
    import hashlib
    cache_key = f"emb:{hashlib.md5(text.lower().encode()).hexdigest()}"
    cached = await (get_redis()).get(cache_key)
    if cached:
        return json.loads(cached)

    response = await client.embeddings.create(model=EMBEDDING_MODEL, input=text)
    vector = response.data[0].embedding
    await (get_redis()).setex(cache_key, EMBEDDING_CACHE_TTL, json.dumps(vector))
    return vector



# ─── pgvector native search ────────────────────────────────────────────────────
async def _pgvector_search(
    db: AsyncSession,
    store_id: int,
    query_vec: list[float],
    top_k: int,
    min_score: float,
) -> list[dict] | None:
    """
    E8: Use PostgreSQL pgvector for O(log N) cosine search.
    Returns None if pgvector extension is not available.
    """
    try:
        from sqlalchemy import text as sa_text
        # Format vector as PostgreSQL array literal
        vec_str = "[" + ",".join(str(v) for v in query_vec) + "]"

        result = await db.execute(
            sa_text("""
                SELECT
                    id,
                    name,
                    price,
                    stock_qty,
                    category,
                    image_url,
                    1 - (embedding_vec <=> :vec ::vector) AS score
                FROM products
                WHERE store_id = :store_id
                  AND is_active = true
                  AND stock_qty > 0
                  AND embedding_vec IS NOT NULL
                ORDER BY embedding_vec <=> :vec ::vector
                LIMIT :limit
            """),
            {"vec": vec_str, "store_id": store_id, "limit": top_k * 2},
        )
        rows = result.fetchall()
        if not rows:
            return None   # no vectors yet — fall back to Python search

        scored = [
            {
                "product_id": row.id,
                "name": row.name,
                "price": row.price,
                "stock": row.stock_qty,
                "category": row.category,
                "image_url": row.image_url,
                "match_score": round(float(row.score), 3),
            }
            for row in rows
            if float(row.score) >= min_score
        ]
        return scored[:top_k]
    except Exception as e:
        # pgvector not installed or column missing — return None to trigger fallback
        logger.debug(f"pgvector search unavailable: {e} — using Python cosine fallback")
        return None


# ─── Main search ──────────────────────────────────────────────────────────────
async def search_products(
    db: AsyncSession,
    store_id: int,
    vision_result: dict,
    top_k: int = 5,
    min_score: float = 0.30,
) -> list[dict]:
    """
    Hybrid search: keyword first, then semantic re-ranking.
    Returns top_k products with match_score, sorted desc.
    """
    product_type = vision_result.get("type", "")
    color = vision_result.get("color", "")
    brand = vision_result.get("brand") or ""
    keywords = vision_result.get("keywords", [])

    # Build semantic query string
    query_text = " ".join(filter(None, [brand, product_type, color] + keywords))

    # ── Step 1: Candidate pool via keyword filter ─────────────────────────────
    search_terms = [t for t in [product_type, brand, color] + keywords if t]

    stmt = select(Product).where(
        Product.store_id == store_id,
        Product.is_active == True,
        Product.stock_qty > 0,
    )

    # Add keyword conditions
    if search_terms:
        conditions = []
        for term in search_terms[:6]:  # limit to avoid huge query
            like = f"%{term.lower()}%"
            conditions.append(Product.name.ilike(like))
            conditions.append(Product.description.ilike(like))
            conditions.append(Product.category.ilike(like))
        stmt = stmt.where(or_(*conditions))

    stmt = stmt.limit(100)  # candidate pool
    result = await db.execute(stmt)
    candidates = result.scalars().all()

    if not candidates:
        # Fallback: return any in-stock products
        stmt2 = select(Product).where(
            Product.store_id == store_id,
            Product.is_active == True,
            Product.stock_qty > 0,
        ).limit(top_k)
        r2 = await db.execute(stmt2)
        candidates = r2.scalars().all()

    if not candidates:
        return []

    # ── Step 2: Semantic re-ranking ───────────────────────────────────────────
    query_vec = await get_embedding(query_text)

    # E8: Try pgvector first (O(log N)), fall back to Python cosine (O(N))
    pgvector_results = await _pgvector_search(db, store_id, query_vec, top_k, min_score)
    if pgvector_results is not None:
        return pgvector_results

    # Python cosine fallback
    scored = []

    for product in candidates:
        # Use stored embedding if available, otherwise compute on the fly
        prod_vec = product.embedding
        if not prod_vec:
            prod_text = f"{product.name} {product.description or ''} {product.category or ''}"
            prod_vec = await get_embedding(prod_text)
            # T5 FIX: persist to avoid recomputing + paying OpenAI on every search
            product.embedding = prod_vec
            db.add(product)

        score = cosine_similarity(query_vec, prod_vec)
        if score >= min_score:
            scored.append({
                "product_id": product.id,
                "name": product.name,
                "price": product.price,
                "stock": product.stock_qty,
                "category": product.category,
                "image_url": product.image_url,
                "match_score": round(score, 3),
            })

    scored.sort(key=lambda x: x["match_score"], reverse=True)
    return scored[:top_k]


async def find_best_match(
    db: AsyncSession,
    store_id: int,
    vision_result: dict,
) -> dict:
    """
    Returns structured match result:
    {
      "found": bool,
      "product_id": int | None,
      "name": str | None,
      "price": float | None,
      "stock": int | None,
      "match_score": float,
      "alternatives": [...]
    }
    """
    results = await search_products(db, store_id, vision_result, top_k=5)

    if not results:
        return {"found": False, "product_id": None, "name": None, "price": None, "stock": None, "match_score": 0.0, "alternatives": []}

    best = results[0]
    alternatives = results[1:4]

    return {
        "found": True,
        "product_id": best["product_id"],
        "name": best["name"],
        "price": best["price"],
        "stock": best["stock"],
        "image_url": best.get("image_url"),
        "match_score": best["match_score"],
        "alternatives": alternatives,
    }
