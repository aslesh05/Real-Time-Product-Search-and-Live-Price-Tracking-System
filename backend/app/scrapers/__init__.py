# app/scrapers/__init__.py
# Scraper package. Currently supports Amazon India.
# Future: Add FlipkartScraper, SnapdealScraper following the same interface.
from app.scrapers.amazon_scraper import AmazonScraper

__all__ = ["AmazonScraper"]