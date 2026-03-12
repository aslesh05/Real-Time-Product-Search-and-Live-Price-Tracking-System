"""
=============================================================================
Module  : api/search.py
Purpose : Handles product search requests and adds ML predictions
=============================================================================
"""

from fastapi import APIRouter, HTTPException, Query
from app.services.search_service import SearchService
from app.utils.logger import setup_logger
from app.analytics.ml_ranker import ProductRanker

logger = setup_logger("search_api")
router = APIRouter()

search_service = SearchService()

# ML ranker instance
ml_ranker = ProductRanker()


@router.get("/search-product", summary="Search Product & Fetch Live Prices")
async def search_product(
    q: str = Query(
        ...,
        min_length=2,
        max_length=200,
        description="Product search query",
        example="gaming laptop",
    ),
    limit: int = Query(
        default=10,
        ge=1,
        le=50,
        description="Maximum number of results",
    ),
):

    logger.info(f"Search request received: query='{q}', limit={limit}")

    try:

        results = await search_service.search(query=q, limit=limit)

    except ValueError as ve:

        logger.warning(f"Validation error during search: {ve}")
        raise HTTPException(status_code=422, detail=str(ve))

    except Exception as e:

        logger.error(f"Unexpected error during search for '{q}': {e}", exc_info=True)

        raise HTTPException(
            status_code=500,
            detail="Failed to fetch product data."
        )

    if not results:

        return {
            "status": "success",
            "query": q,
            "count": 0,
            "results": [],
            "message": "No results found."
        }

    # -------------------------------------------------
    # Predict ML tier for each product
    # -------------------------------------------------

    for product in results:

        try:
            product["ml_tier"] = ml_ranker.predict_tier(product)
        except Exception:
            product["ml_tier"] = "Unknown"

    return {
        "status": "success",
        "query": q,
        "count": len(results),
        "results": results
    }