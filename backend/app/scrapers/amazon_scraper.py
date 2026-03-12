"""
=============================================================================
Module  : scrapers/amazon_scraper.py
Purpose : Selenium-based web scraper targeting Amazon India (amazon.in).
          Enhanced with robust multi-fallback extraction logic.
=============================================================================
"""

import random
import time
import re
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    WebDriverException,
)

# Kafka producer
from app.streaming.kafka_producer import send_product

from app.utils.logger import setup_logger

logger = setup_logger("amazon_scraper")


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

AMAZON_BASE_URL = "https://www.amazon.in"
AMAZON_SEARCH_URL = "https://www.amazon.in/s?k="

MAX_RETRIES = 3
MIN_DELAY_SECONDS = 2.0
MAX_DELAY_SECONDS = 5.0

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/145.0.7632.76 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/144.0.7626.121 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/145.0.7632.76 Safari/537.36",
]

# Enhanced selector strategies
SELECTORS = {
    "product_container": "div[data-component-type='s-search-result']",
    
    # Multiple fallback strategies for each field
    "title": [
        "h2 a span",
        "h2 span.a-text-normal",
        "h2.a-size-mini span",
        "span.a-size-medium.a-color-base.a-text-normal",
        "span.a-size-base-plus.a-color-base.a-text-normal",
        "h2 a.a-link-normal span",
        "div.s-title-instructions-style h2 span",
        "h2.s-line-clamp-2 span",
        "div[data-cy='title-recipe'] h2 span",
    ],
    
    "price_whole": [
        "span.a-price-whole",
        "span.a-price span.a-offscreen",
        "span.a-color-price",
        "span[data-a-color='price']",
    ],
    
    "rating": [
        "span.a-icon-alt",
        "i.a-icon-star-small span.a-icon-alt",
        "span[aria-label*='out of 5 stars']",
        "i[class*='a-star'] span",
    ],
    
    "rating_count": [
        "span.a-size-base.s-underline-text",
        "span[aria-label*='ratings']",
        "a span.a-size-base",
    ],
    
    "availability": [
        "span.a-size-base.a-color-secondary",
        "span.a-size-base.a-color-price",
        "div.a-row.a-size-base.a-color-secondary span",
        "span[aria-label*='stock']",
    ],
    
    "product_link": [
        "h2 a.a-link-normal",
        "a.a-link-normal.s-no-outline",
        "a.s-line-clamp-2",
        "div[data-cy='title-recipe'] a",
    ],
    
    "brand": [
        "span.a-size-base-plus.a-color-base",
        "h5 span.a-size-base.a-color-secondary",
        "span.a-color-secondary.a-text-bold",
        "div.a-row.a-size-base span.a-size-base",
    ],
}


# ---------------------------------------------------------------------------
# Scraper Class
# ---------------------------------------------------------------------------

class AmazonScraper:
    """Amazon India Selenium Scraper with Enhanced Extraction"""

    def __init__(self):
        self.driver: Optional[webdriver.Chrome] = None
        self._initialize_driver()

    # ------------------------------------------------------------------
    # Driver Setup
    # ------------------------------------------------------------------

    def _initialize_driver(self) -> None:
        """Initialize Chrome WebDriver with anti-detection measures"""
        try:
            options = Options()

            # Headless mode
            options.add_argument("--headless=new")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--window-size=1920,1080")

            # Anti-detection
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_experimental_option(
                "excludeSwitches", ["enable-automation"]
            )
            options.add_experimental_option(
                "useAutomationExtension", False
            )

            # Random user agent
            user_agent = random.choice(USER_AGENTS)
            options.add_argument(f"--user-agent={user_agent}")

            # Disable images for faster loading
            options.add_experimental_option(
                "prefs",
                {"profile.managed_default_content_settings.images": 2},
            )

            driver_path = Path(
                r"D:\BigData\FINAL\backend\drivers\chromedriver.exe"
            )

            if not driver_path.exists():
                raise FileNotFoundError(
                    f"ChromeDriver not found at {driver_path}"
                )

            service = Service(str(driver_path))

            self.driver = webdriver.Chrome(
                service=service,
                options=options
            )

            # Remove webdriver property
            self.driver.execute_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )

            logger.info("✓ Chrome WebDriver initialized successfully")

        except Exception as e:
            logger.error(
                f"✗ ChromeDriver initialization failed: {e}",
                exc_info=True
            )
            raise

    # ------------------------------------------------------------------
    # Utility Methods
    # ------------------------------------------------------------------

    @staticmethod
    def _random_delay(min_s=MIN_DELAY_SECONDS, max_s=MAX_DELAY_SECONDS):
        """Add random delay to mimic human behavior"""
        time.sleep(round(random.uniform(min_s, max_s), 2))

    # ------------------------------------------------------------------

    def _is_captcha_page(self) -> bool:
        """Detect if current page is a CAPTCHA challenge"""
        try:
            src = self.driver.page_source.lower()
            return any(
                keyword in src
                for keyword in (
                    "captcha",
                    "enter the characters",
                    "unusual traffic",
                    "robot check",
                )
            )
        except Exception:
            return False

    # ------------------------------------------------------------------

    def _safe_extract_text(self, card, selectors: List[str]) -> Optional[str]:
        """
        Try multiple selectors until one succeeds.
        Returns the first non-empty text found.
        """
        for selector in selectors:
            try:
                element = card.find_element(By.CSS_SELECTOR, selector)
                text = element.text.strip()
                if text:
                    return text
            except (NoSuchElementException, Exception):
                continue
        return None

    # ------------------------------------------------------------------

    def _safe_extract_attribute(
        self, 
        card, 
        selectors: List[str], 
        attribute: str
    ) -> Optional[str]:
        """
        Try multiple selectors to extract an attribute.
        Returns the first non-empty attribute value found.
        """
        for selector in selectors:
            try:
                element = card.find_element(By.CSS_SELECTOR, selector)
                attr_value = element.get_attribute(attribute)
                if attr_value:
                    return attr_value
            except (NoSuchElementException, Exception):
                continue
        return None

    # ------------------------------------------------------------------

    def _parse_price(self, price_text: str) -> Optional[float]:
        """
        Parse price from various formats:
        - ₹1,29,999
        - ₹999.00
        - 1,299
        - Rs. 1999
        """
        if not price_text:
            return None
        
        try:
            # Remove currency symbols and commas
            cleaned = re.sub(r'[₹,Rs.\s]', '', price_text)
            # Remove trailing decimal point
            cleaned = cleaned.rstrip('.')
            
            if cleaned.replace('.', '', 1).isdigit():
                return float(cleaned)
        except Exception as e:
            logger.debug(f"Price parsing failed for '{price_text}': {e}")
        
        return None

    # ------------------------------------------------------------------

    def _parse_rating(self, rating_text: str) -> Optional[float]:
        """
        Parse rating from formats:
        - '4.5 out of 5 stars'
        - '4.5'
        - '4.5 stars'
        """
        if not rating_text:
            return None
        
        try:
            # Extract first number with optional decimal
            match = re.search(r'(\d+\.?\d*)', rating_text)
            if match:
                rating = float(match.group(1))
                # Validate rating is between 0 and 5
                if 0 <= rating <= 5:
                    return rating
        except Exception as e:
            logger.debug(f"Rating parsing failed for '{rating_text}': {e}")
        
        return None

    # ------------------------------------------------------------------

    def _clean_url(self, url: str) -> str:
        """Clean and validate product URL"""
        if not url:
            return "N/A"
        
        # Handle relative URLs
        if url.startswith("/"):
            url = AMAZON_BASE_URL + url
        
        # Remove tracking parameters for cleaner URLs
        if "?" in url:
            url = url.split("?")[0]
        
        return url

    # ------------------------------------------------------------------
    # Main Search Method
    # ------------------------------------------------------------------

    def search_products(
        self,
        query: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search Amazon India for products and extract data.
        Includes retry logic for robustness.
        """
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                logger.info(f"[Attempt {attempt}/{MAX_RETRIES}] Searching for '{query}'")
                return self._execute_search(query, limit)

            except WebDriverException as e:
                logger.warning(f"WebDriver error on attempt {attempt}: {e}")
                
                if attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)  # Exponential backoff
                    self._reinitialize_driver()
                else:
                    logger.error("Max retries reached. Returning empty results.")
                    return []

            except Exception as e:
                logger.error(
                    f"Unexpected error during search: {e}",
                    exc_info=True
                )
                return []

        return []

    # ------------------------------------------------------------------

    def _execute_search(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Execute the search and extract products"""
        
        # Navigate to search page
        search_url = AMAZON_SEARCH_URL + query.replace(" ", "+")
        logger.info(f"Navigating to: {search_url}")
        self.driver.get(search_url)

        # Wait for page load
        self._random_delay(3, 6)

        # Check for CAPTCHA
        if self._is_captcha_page():
            logger.warning("⚠ CAPTCHA detected — aborting search")
            return []

        # Wait for product cards to load
        try:
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, SELECTORS["product_container"])
                )
            )
        except TimeoutException:
            logger.warning("Timeout: No product cards found")
            return []

        # Find all product cards
        cards = self.driver.find_elements(
            By.CSS_SELECTOR,
            SELECTORS["product_container"]
        )

        logger.info(f"Found {len(cards)} product cards on page")

        # Extract products
        results = []
        timestamp = datetime.utcnow().isoformat()

        for idx, card in enumerate(cards[:limit], 1):
            logger.debug(f"Processing card {idx}/{min(limit, len(cards))}")
            
            product = self._extract_product(card, timestamp)

            if product and product.get("product_name"):
                results.append(product)
                
                # Stream to Kafka
                try:
                    send_product(product)
                    logger.info(f"✓ Streamed: {product['product_name'][:50]}...")
                except Exception as e:
                    logger.warning(f"Kafka streaming failed: {e}")
            else:
                logger.debug(f"Skipped card {idx} — incomplete data")

        logger.info(f"Successfully extracted {len(results)} products")
        return results

    # ------------------------------------------------------------------
    # Enhanced Product Extraction
    # ------------------------------------------------------------------

    def _extract_product(
        self, 
        card, 
        timestamp: str
    ) -> Optional[Dict[str, Any]]:
        """
        Extract all product fields with robust fallback strategies.
        Returns None if critical fields (name) are missing.
        """
        
        # ==================== PRODUCT NAME ====================
        product_name = self._safe_extract_text(card, SELECTORS["title"])
        
        if not product_name:
            # Last resort: try getting any h2 text
            try:
                h2_element = card.find_element(By.TAG_NAME, "h2")
                product_name = h2_element.text.strip()
            except Exception:
                pass
        
        # If we still don't have a name, skip this product
        if not product_name:
            logger.debug("Product name not found — skipping card")
            return None

        # ==================== PRICE ====================
        price = None
        price_text = self._safe_extract_text(card, SELECTORS["price_whole"])
        
        if price_text:
            price = self._parse_price(price_text)
        
        # Fallback: try extracting from offscreen price
        if price is None:
            offscreen_price = self._safe_extract_attribute(
                card, 
                ["span.a-price span.a-offscreen"],
                "textContent"
            )
            if offscreen_price:
                price = self._parse_price(offscreen_price)

        # ==================== RATING ====================
        rating = None
        rating_text = self._safe_extract_text(card, SELECTORS["rating"])
        
        if rating_text:
            rating = self._parse_rating(rating_text)

        # ==================== RATING COUNT ====================
        rating_count = None
        rating_count_text = self._safe_extract_text(card, SELECTORS["rating_count"])
        
        if rating_count_text:
            # Extract number from text like "(1,234)" or "1,234 ratings"
            match = re.search(r'([\d,]+)', rating_count_text.replace(',', ''))
            if match:
                try:
                    rating_count = int(match.group(1))
                except ValueError:
                    pass

        # ==================== BRAND ====================
        brand = self._safe_extract_text(card, SELECTORS["brand"])
        
        # If brand not found, try extracting from title
        if not brand and product_name:
            # Common pattern: "Brand Name Product Type"
            # Take first word as potential brand
            first_word = product_name.split()[0] if product_name else None
            if first_word and len(first_word) > 2:
                brand = first_word

        # ==================== AVAILABILITY ====================
        availability = "Available"
        availability_text = self._safe_extract_text(card, SELECTORS["availability"])
        
        if availability_text:
            availability = availability_text
        else:
            # Check if price exists as availability indicator
            if price is None:
                availability = "Currently Unavailable"

        # ==================== URL ====================
        url = "N/A"
        href = self._safe_extract_attribute(
            card, 
            SELECTORS["product_link"],
            "href"
        )
        
        if href:
            url = self._clean_url(href)

        # ==================== IMAGE URL (BONUS) ====================
        image_url = None
        try:
            img_element = card.find_element(By.CSS_SELECTOR, "img.s-image")
            image_url = img_element.get_attribute("src")
        except Exception:
            pass

        # ==================== BUILD PRODUCT DICT ====================
        product = {
            "product_name": product_name,
            "price": price,
            "rating": rating,
            "rating_count": rating_count,
            "brand": brand,
            "availability": availability,
            "url": url,
            "image_url": image_url,
            "platform": "Amazon India",
            "timestamp": timestamp,
        }

        return product

    # ------------------------------------------------------------------
    # Cleanup Methods
    # ------------------------------------------------------------------

    def _reinitialize_driver(self):
        """Reinitialize driver after failure"""
        logger.info("Reinitializing WebDriver...")
        self.close()
        self._initialize_driver()

    # ------------------------------------------------------------------

    def close(self):
        """Close the browser and clean up resources"""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("WebDriver closed")
            except Exception as e:
                logger.debug(f"Error closing driver: {e}")
            
            self.driver = None

    # ------------------------------------------------------------------
    # Context Manager Support
    # ------------------------------------------------------------------

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False


# ---------------------------------------------------------------------------
# Example Usage
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    """Test the scraper independently"""
    
    with AmazonScraper() as scraper:
        products = scraper.search_products("laptop", limit=5)
        
        print(f"\n{'='*70}")
        print(f"Extracted {len(products)} products:")
        print(f"{'='*70}\n")
        
        for idx, product in enumerate(products, 1):
            print(f"{idx}. {product['product_name'][:60]}")
            print(f"   Price: ₹{product['price']}")
            print(f"   Rating: {product['rating']} ({product['rating_count']} reviews)")
            print(f"   Brand: {product['brand']}")
            print(f"   Status: {product['availability']}")
            print(f"   URL: {product['url'][:80]}...")
            print()