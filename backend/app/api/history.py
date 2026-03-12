"""
=============================================================================
Module  : api/history.py
Purpose : Returns historical price data for a given product name.
          Enables the frontend to render time-series price charts/tables.
Layer   : API Layer → Analytics Layer → Storage Layer
=============================================================================
"""

from fastapi import APIRouter, HTTPException, Query
from app.analytics.price_analyzer import PriceAnalyzer
from app.utils.logger import setup_logger

logger = setup_logger("history_api")
router = APIRouter()

# PriceAnalyzer queries the database and computes analytics
price_analyzer = PriceAnalyzer()


@router.get("/price-history", summary="Get Historical Price Data for a Product")
async def price_history(
    product: str = Query(
        ...,
        min_length=2,
        max_length=200,
        description="Product name to retrieve price history for",
        example="Apple iPhone 15",
    ),
    days: int = Query(
        default=30,
        ge=1,
        le=365,
        description="Number of past days to fetch history for (1–365)",
    ),
):
    """
    Retrieves stored historical prices for a product from the SQLite database
    and enriches the response with analytics:
    - Price timeline (timestamp + price pairs)
    - Min / Max / Average prices
    - Price change percentage (first vs latest)
    - Availability timeline
    """
    logger.info(f"Price history request: product='{product}', days={days}")

    try:
        history_data = price_analyzer.get_price_history(product_name=product, days=days)
    except Exception as e:
        logger.error(f"Error fetching history for '{product}': {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve price history. Please try again.",
        )

    if not history_data.get("records"):
        return {
            "status": "success",
            "product": product,
            "days": days,
            "records": [],
            "analytics": {},
            "message": "No historical data found for this product.",
        }

    return {
        "status": "success",
        "product": product,
        "days": days,
        **history_data,
    }