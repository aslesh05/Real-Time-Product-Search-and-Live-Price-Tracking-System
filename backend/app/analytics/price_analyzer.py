"""
=============================================================================
Module  : analytics/price_analyzer.py
Purpose : Price Analytics Engine.

Computes:
- Min / Max / Average price
- Price trend
- Price change %
- Volatility
- Future price prediction
- Chart data for frontend graphs
=============================================================================
"""

import statistics
from typing import Dict, Any, List

import numpy as np
from sklearn.linear_model import LinearRegression

from app.storage.database import StorageService
from app.utils.logger import setup_logger

logger = setup_logger("price_analyzer")


class PriceAnalyzer:
    """
    Retrieves and analyzes historical price records for a given product.
    """

    def __init__(self):
        self.storage = StorageService()

    # ------------------------------------------------------------------
    # Main Entry Point
    # ------------------------------------------------------------------

    def get_price_history(self, product_name: str, days: int = 30) -> Dict[str, Any]:

        logger.info(
            f"Fetching price history for '{product_name}' over past {days} days..."
        )

        records = self.storage.get_history_by_product(
            product_name=product_name,
            days=days
        )

        if not records:
            return {"records": [], "analytics": {}}

        analytics = self._compute_analytics(records)

        return {
            "records": records,
            "analytics": analytics
        }

    # ------------------------------------------------------------------
    # Core Analytics
    # ------------------------------------------------------------------

    def _compute_analytics(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:

        prices = [r["price"] for r in records if r.get("price") is not None]

        if not prices:
            return {
                "total_records": len(records),
                "prices_available": 0
            }

        min_price = round(min(prices), 2)
        max_price = round(max(prices), 2)
        avg_price = round(statistics.mean(prices), 2)
        median_price = round(statistics.median(prices), 2)

        first_price = prices[0]
        latest_price = prices[-1]

        change_pct = 0.0
        if first_price > 0:
            change_pct = round(((latest_price - first_price) / first_price) * 100, 2)

        trend = self._detect_trend(prices)

        volatility = None
        if len(prices) >= 3:
            try:
                volatility = round(statistics.stdev(prices), 2)
            except statistics.StatisticsError:
                pass

        # Future price prediction
        predicted_price = self._predict_future_price(prices)

        # Chart data
        chart_data = self._prepare_chart_data(records)

        return {
            "total_records": len(records),
            "prices_available": len(prices),

            "min_price": min_price,
            "max_price": max_price,
            "avg_price": avg_price,
            "median_price": median_price,

            "first_price": round(first_price, 2),
            "latest_price": round(latest_price, 2),

            "price_change_pct": change_pct,
            "trend": trend,

            "volatility_std_dev": volatility,

            "predicted_price_next_week": predicted_price,

            "chart_data": chart_data
        }

    # ------------------------------------------------------------------
    # Trend Detection
    # ------------------------------------------------------------------

    @staticmethod
    def _detect_trend(prices: List[float]) -> str:

        if len(prices) < 3:
            return "insufficient data"
        x = np.arange(len(prices))
        y = np.array(prices)
        slope = np.polyfit(x, y, 1)[0]
        if slope > 0.5:
            return "rising 📈"
        elif slope < -0.5:
            return "falling 📉"
        else:
            return "stable ➖"

    # ------------------------------------------------------------------
    # Future Price Prediction (ML)
    # ------------------------------------------------------------------

    def _predict_future_price(self, prices: List[float], days_ahead: int = 7):

        if len(prices) < 5:
            return None

        X = np.arange(len(prices)).reshape(-1, 1)
        y = np.array(prices)

        model = LinearRegression()
        model.fit(X, y)

        future_day = np.array([[len(prices) + days_ahead]])

        prediction = model.predict(future_day)[0]

        return round(float(prediction), 2)

    # ------------------------------------------------------------------
    # Chart Data
    # ------------------------------------------------------------------

    def _prepare_chart_data(self, records: List[Dict[str, Any]]) -> Dict[str, List]:

        timestamps = []
        prices = []

        for r in records:
            if r.get("price") is not None:
                timestamps.append(r["timestamp"])
                prices.append(r["price"])

        return {
            "timestamps": timestamps,
            "prices": prices
        }