"""
=============================================================================
Module  : ingestion/data_pipeline.py
Purpose : Data Ingestion and Normalization Pipeline.

          Raw scraped data from the scraper is:
          1. Validated — ensures required fields are present and typed.
          2. Normalized — standardizes field names, types, and formats.
          3. Deduplicated — removes exact duplicates in a batch.
          4. Enriched — adds computed fields (e.g., price category).

Architecture Note:
  In production at scale, this layer would be replaced by:
  - Apache Kafka (for streaming ingestion)
  - Apache Spark (for batch processing & normalization)
  - Apache Airflow (for orchestration)
  For this prototype, we simulate the same separation of concerns in Python.

Layer: Data Ingestion Layer (between Scraper and Storage)
=============================================================================
"""

import re
from typing import List, Dict, Any, Optional
from datetime import datetime

from app.models.product import ProductRecord
from app.utils.logger import setup_logger

logger = setup_logger("data_pipeline")


class DataIngestionPipeline:
    """
    Processes a batch of raw scraped product dicts and returns
    a list of validated, normalized ProductRecord objects ready
    for persistence in the storage layer.

    Designed to mimic the stages of a real Big Data pipeline:
    Stage 1: Raw Ingestion  → Accept raw dicts from scraper
    Stage 2: Validation     → Drop invalid/incomplete records
    Stage 3: Normalization  → Standardize types and values
    Stage 4: Deduplication  → Remove duplicate records within batch
    Stage 5: Enrichment     → Add computed metadata
    """

    def process(self, raw_records: List[Dict[str, Any]]) -> List[ProductRecord]:
        """
        Main entry point. Accepts a list of raw dicts and returns
        a list of clean ProductRecord objects.
        """
        logger.info(f"Ingestion pipeline started with {len(raw_records)} raw records.")

        validated    = self._validate(raw_records)
        normalized   = self._normalize(validated)
        deduplicated = self._deduplicate(normalized)
        enriched     = self._enrich(deduplicated)

        logger.info(
            f"Pipeline complete: {len(raw_records)} in → "
            f"{len(enriched)} clean records out."
        )
        return enriched

    # ------------------------------------------------------------------
    # Stage 2: Validation
    # ------------------------------------------------------------------
    def _validate(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Drops records that are missing critical fields.
        A record is valid if it has at least: product_name, timestamp, platform.
        Price can be None (some products don't show price until cart).
        """
        valid = []
        for i, record in enumerate(records):
            issues = []

            if not record.get("product_name", "").strip():
                issues.append("missing product_name")
            if not record.get("timestamp"):
                issues.append("missing timestamp")
            if not record.get("platform"):
                issues.append("missing platform")

            if issues:
                logger.debug(f"Record {i+1} dropped (validation): {', '.join(issues)}")
                continue

            valid.append(record)

        logger.info(f"Validation: {len(valid)}/{len(records)} records passed.")
        return valid

    # ------------------------------------------------------------------
    # Stage 3: Normalization
    # ------------------------------------------------------------------
    def _normalize(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Standardizes all field types and values:
        - product_name : stripped, title-cased, max 500 chars
        - price        : float (INR) or None
        - availability : standardized string
        - url          : cleaned URL string
        - timestamp    : validated ISO 8601 string
        """
        normalized = []
        for record in records:
            try:
                norm = {}

                # Product name: clean & truncate
                norm["product_name"] = record["product_name"].strip()[:500]

                # Price: ensure float or None
                raw_price = record.get("price")
                norm["price"] = self._normalize_price(raw_price)

                # Availability: clean string
                avail = record.get("availability", "Unknown").strip()
                norm["availability"] = avail if avail else "Unknown"

                # URL: basic sanity check
                url = record.get("url", "").strip()
                norm["url"] = url if url.startswith("http") else "N/A"

                # Platform: trim
                norm["platform"] = record.get("platform", "Unknown").strip()

                # Timestamp: validate and standardize
                norm["timestamp"] = self._normalize_timestamp(
                    record.get("timestamp", "")
                )

                normalized.append(norm)

            except Exception as e:
                logger.warning(f"Normalization failed for record: {e}")
                continue

        logger.info(f"Normalization complete: {len(normalized)} records processed.")
        return normalized

    def _normalize_price(self, raw_price) -> Optional[float]:
        """
        Convert various price formats to float (INR) or None.
        Handles: 1299, 1299.0, "1,299", "₹1,299.00", None, ""
        """
        if raw_price is None:
            return None
        if isinstance(raw_price, (int, float)):
            return float(raw_price) if raw_price > 0 else None

        # String cleanup
        price_str = str(raw_price).strip()
        price_str = re.sub(r"[₹,\s]", "", price_str)  # Remove ₹, commas, spaces
        price_str = price_str.rstrip(".")              # Remove trailing dot

        try:
            price_val = float(price_str)
            return price_val if price_val > 0 else None
        except (ValueError, TypeError):
            return None

    def _normalize_timestamp(self, raw_ts: str) -> str:
        """
        Validate and standardize timestamp to ISO 8601.
        Falls back to current time if parsing fails.
        """
        try:
            # Try parsing the timestamp as-is
            dt = datetime.fromisoformat(str(raw_ts))
            return dt.isoformat()
        except (ValueError, TypeError):
            # Fallback: current time
            logger.debug(f"Invalid timestamp '{raw_ts}' — using current time.")
            return datetime.now().isoformat()

    # ------------------------------------------------------------------
    # Stage 4: Deduplication
    # ------------------------------------------------------------------
    def _deduplicate(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Removes exact duplicates within the current batch.
        Deduplication key: (product_name, platform, price).
        Note: Identical products can appear multiple times with different prices
        on different days — this only deduplicates within a single scrape batch.
        """
        seen = set()
        unique = []
        for record in records:
            key = (record["product_name"], record["platform"], record["price"])
            if key not in seen:
                seen.add(key)
                unique.append(record)

        removed = len(records) - len(unique)
        if removed:
            logger.info(f"Deduplication: removed {removed} duplicate(s).")

        return unique

    # ------------------------------------------------------------------
    # Stage 5: Enrichment
    # ------------------------------------------------------------------
    def _enrich(self, records: List[Dict[str, Any]]) -> List[ProductRecord]:
        """
        Adds computed metadata to each record and converts to ProductRecord.
        - price_category : Budget / Mid-Range / Premium / Not Listed
        """
        enriched = []
        for record in records:
            record["price_category"] = self._categorize_price(record["price"])
            enriched.append(ProductRecord(**record))
        return enriched

    @staticmethod
    def _categorize_price(price: Optional[float]) -> str:
        """
        Classifies price into a human-readable tier.
        Thresholds are approximate INR price bands for consumer electronics.
        """
        if price is None:
            return "Not Listed"
        if price < 5_000:
            return "Budget"
        if price < 20_000:
            return "Mid-Range"
        return "Premium"