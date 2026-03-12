"""
=============================================================================
Module  : models/product.py
Purpose : Pydantic data models for the system.

          ProductRecord is the canonical data structure flowing through
          the entire pipeline — from scraper output to database storage
          to API response.

Why Pydantic?
  - Auto-validation on construction (wrong types raise clear errors)
  - Easy JSON serialization/deserialization
  - Integrates natively with FastAPI request/response schemas
=============================================================================
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class ProductRecord(BaseModel):
    """
    Canonical product price record.
    Represents a single price snapshot of a product on a given platform
    at a specific point in time.

    This is the primary data unit flowing through the pipeline:
    Scraper → Pipeline → [ProductRecord] → Storage → API
    """

    # Core fields (required)
    product_name: str = Field(..., min_length=1, max_length=500, description="Full product title")
    platform:     str = Field(..., description="E-commerce platform (e.g., 'Amazon India')")
    timestamp:    str = Field(..., description="ISO 8601 timestamp of scrape")

    # Price fields (optional — some products hide price until cart)
    price:         Optional[float] = Field(None, ge=0, description="Price in INR")
    availability:  str             = Field("Unknown", description="Availability status")
    url:           str             = Field("N/A",     description="Product page URL")

    # Enriched/computed fields (added by ingestion pipeline)
    price_category: Optional[str] = Field(None, description="Budget / Mid-Range / Premium")

    @field_validator("price", mode="before")
    @classmethod
    def validate_price(cls, v):
        """Accept int, float, or None. Reject negative values."""
        if v is None:
            return None
        try:
            price = float(v)
            return price if price >= 0 else None
        except (TypeError, ValueError):
            return None

    @field_validator("timestamp", mode="before")
    @classmethod
    def validate_timestamp(cls, v):
        """Ensure timestamp is a non-empty string. Default to now if missing."""
        if not v:
            return datetime.now().isoformat()
        return str(v)

    def to_dict(self) -> dict:
        """Convert to plain dict for database insertion or JSON response."""
        return {
            "product_name":   self.product_name,
            "platform":       self.platform,
            "timestamp":      self.timestamp,
            "price":          self.price,
            "availability":   self.availability,
            "url":            self.url,
            "price_category": self.price_category,
        }

    class Config:
        # Allow ORM-style attribute access (useful if we switch to SQLAlchemy)
        from_attributes = True


class SearchResponse(BaseModel):
    """API response wrapper for search results."""
    status:  str              = "success"
    query:   str
    count:   int
    results: list[dict]


class HistoryResponse(BaseModel):
    """API response wrapper for price history."""
    status:    str
    product:   str
    days:      int
    records:   list[dict]
    analytics: dict