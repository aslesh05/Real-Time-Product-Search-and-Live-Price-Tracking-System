"""
=============================================================================
Module  : services/search_service.py
Purpose : Search Service — orchestrates scraping, ingestion, storage,
          and ML analytics.
=============================================================================
"""

import asyncio
from typing import List, Dict, Any

from app.scrapers.amazon_scraper import AmazonScraper
from app.ingestion.data_pipeline import DataIngestionPipeline
from app.storage.database import StorageService
from app.analytics.ml_ranker import ProductRanker
from app.utils.logger import setup_logger

logger = setup_logger("search_service")


class SearchService:

    def __init__(self):

        self.pipeline = DataIngestionPipeline()
        self.storage = StorageService()

        # ML model instance
        self.ml_ranker = ProductRanker()

        # train model once if possible
        try:
            self.ml_ranker.train_model()
            logger.info("ML model trained successfully.")
        except Exception as e:
            logger.warning(f"ML model training skipped: {e}")

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:

        logger.info(f"SearchService.search() called: query='{query}', limit={limit}")

        # ----------------------------------------------------------
        # Step 1: Scrape Amazon
        # ----------------------------------------------------------
        logger.info("Step 1/5: Launching Amazon scraper...")

        raw_data = await asyncio.to_thread(self._scrape, query, limit)

        if not raw_data:
            logger.warning(f"Scraper returned no data for query: '{query}'")
            return []

        logger.info(f"Step 1/5: Scraper returned {len(raw_data)} raw records.")

        # ----------------------------------------------------------
        # Step 2: Ingestion Pipeline
        # ----------------------------------------------------------
        logger.info("Step 2/5: Running ingestion pipeline...")

        clean_records = self.pipeline.process(raw_data)

        if not clean_records:
            logger.warning("Ingestion pipeline produced 0 valid records.")
            return []

        logger.info(f"Step 2/5: Pipeline produced {len(clean_records)} clean records.")

        # ----------------------------------------------------------
        # Step 3: Store in Database
        # ----------------------------------------------------------
        logger.info("Step 3/5: Persisting records to database...")

        try:
            self.storage.insert_records(clean_records)
        except Exception as e:
            logger.error(f"Storage insert failed (non-fatal): {e}")

        # ----------------------------------------------------------
        # Step 4: Convert records to dict
        # ----------------------------------------------------------
        results = [record.to_dict() for record in clean_records]

        # ----------------------------------------------------------
        # Step 5: Apply ML Prediction
        # ----------------------------------------------------------
        logger.info("Step 5/5: Running ML tier prediction...")

        for product in results:
            try:
                product["ml_tier"] = self.ml_ranker.predict_tier(product)
            except Exception:
                product["ml_tier"] = "Unknown"

        logger.info(f"SearchService.search() complete: returning {len(results)} results.")

        return results

    def _scrape(self, query: str, limit: int) -> List[Dict[str, Any]]:

        with AmazonScraper() as scraper:
            return scraper.search_products(query=query, limit=limit)